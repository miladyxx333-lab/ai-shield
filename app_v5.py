"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD v5.0: TRUE ADVERSARIAL ATTACK (AI vs AI)                 ║
║                                                                              ║
║  This version uses REAL machine learning to attack AI:                       ║
║  - PyTorch neural network as surrogate                                       ║
║  - Gradient-based adversarial perturbations                                  ║
║  - MI-FGSM (Momentum Iterative FGSM) for transferability                    ║
║  - Feature-level attacks targeting image encoders                           ║
║                                                                              ║
║  The key insight: Adversarial attacks TRANSFER between models.              ║
║  An attack crafted against ResNet often fools CLIP, VAE, etc.               ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import numpy as np
from PIL import Image
import gradio as gr
import tempfile
import os
import time

# Check for PyTorch
try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    import torchvision.transforms as transforms
    import torchvision.models as models
    TORCH_AVAILABLE = True
    print("✓ PyTorch disponible - Modo ataque adversarial REAL activado")
except ImportError:
    TORCH_AVAILABLE = False
    print("⚠ PyTorch no disponible - Instalando en modo fallback...")


# ============================================================================
# TRUE ADVERSARIAL ATTACK ENGINE (Requires PyTorch)
# ============================================================================

if TORCH_AVAILABLE:
    
    class FeatureExtractor(nn.Module):
        """
        Uses a pretrained model to extract features.
        We attack these features to corrupt semantic understanding.
        """
        def __init__(self):
            super().__init__()
            # Use ResNet18 as surrogate (small, fast, features transfer well)
            self.model = models.resnet18(pretrained=True)
            self.model.eval()
            
            # We'll attack intermediate features, not just output
            self.features = []
            
            # Hook to capture intermediate layers
            def hook_fn(module, input, output):
                self.features.append(output)
            
            # Register hooks on key layers
            self.model.layer2.register_forward_hook(hook_fn)
            self.model.layer3.register_forward_hook(hook_fn)
            self.model.layer4.register_forward_hook(hook_fn)
            
        def forward(self, x):
            self.features = []
            output = self.model(x)
            return output, self.features
    
    
    class AdversarialAttacker:
        """
        Generates TRUE adversarial perturbations using gradient-based attacks.
        
        Uses MI-FGSM (Momentum Iterative FGSM) which is known to produce
        more transferable adversarial examples.
        """
        
        def __init__(self, strength: float = 0.5, device: str = None):
            self.strength = np.clip(strength, 0.1, 1.0)
            
            # Epsilon controls perturbation magnitude
            # 8/255 to 32/255 range (standard in adversarial research)
            self.epsilon = (8 + 24 * strength) / 255.0
            
            # Attack iterations (more = stronger but slower)
            self.num_iterations = int(10 + 20 * strength)
            
            # Step size
            self.alpha = self.epsilon / self.num_iterations * 1.5
            
            # Momentum decay
            self.momentum = 0.9
            
            # Device
            if device is None:
                self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            else:
                self.device = torch.device(device)
            
            # Load feature extractor
            self.model = FeatureExtractor().to(self.device)
            self.model.eval()
            
            # Preprocessing for model
            self.preprocess = transforms.Compose([
                transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                                   std=[0.229, 0.224, 0.225])
            ])
            
        def compute_feature_loss(self, features_adv, features_orig):
            """
            Compute loss that maximizes feature difference.
            We want to CORRUPT the features, not preserve them.
            """
            loss = 0
            for f_adv, f_orig in zip(features_adv, features_orig):
                # Maximize L2 distance (corrupt features)
                loss += -F.mse_loss(f_adv, f_orig)
                
                # Also attack feature statistics (mean, variance)
                loss += -F.mse_loss(f_adv.mean(dim=[2,3]), f_orig.mean(dim=[2,3])) * 0.5
                loss += -F.mse_loss(f_adv.std(dim=[2,3]), f_orig.std(dim=[2,3])) * 0.5
            
            return loss
        
        def mi_fgsm_attack(self, image_tensor: torch.Tensor) -> torch.Tensor:
            """
            Momentum Iterative FGSM - produces transferable adversarial examples.
            
            Key insight: Momentum stabilizes gradients and helps escape poor local optima,
            leading to perturbations that transfer better to other models.
            """
            # Clone and require grad
            x_adv = image_tensor.clone().detach().requires_grad_(True)
            x_orig = image_tensor.clone().detach()
            
            # Get original features (target to corrupt)
            with torch.no_grad():
                _, features_orig = self.model(self.preprocess(x_orig))
            
            # Initialize momentum
            momentum_grad = torch.zeros_like(x_adv)
            
            for i in range(self.num_iterations):
                x_adv.requires_grad_(True)
                
                # Forward pass
                _, features_adv = self.model(self.preprocess(x_adv))
                
                # Compute loss (maximize feature corruption)
                loss = self.compute_feature_loss(features_adv, features_orig)
                
                # Backward pass
                self.model.zero_grad()
                loss.backward()
                
                # Get gradient
                grad = x_adv.grad.data
                
                # Normalize gradient (L1 norm for stability)
                grad_norm = grad / (torch.abs(grad).mean(dim=[1,2,3], keepdim=True) + 1e-10)
                
                # Update momentum
                momentum_grad = self.momentum * momentum_grad + grad_norm
                
                # Sign of momentum gradient (FGSM step)
                x_adv = x_adv.detach() + self.alpha * momentum_grad.sign()
                
                # Project back to epsilon-ball
                perturbation = torch.clamp(x_adv - x_orig, -self.epsilon, self.epsilon)
                x_adv = torch.clamp(x_orig + perturbation, 0, 1)
            
            return x_adv.detach()
        
        def diverse_input_attack(self, image_tensor: torch.Tensor) -> torch.Tensor:
            """
            DI-FGSM: Uses input diversity (random transforms) during attack.
            This makes the attack more robust and transferable.
            """
            # Apply MI-FGSM with random augmentations
            x_adv = image_tensor.clone().detach()
            x_orig = image_tensor.clone().detach()
            
            momentum_grad = torch.zeros_like(x_adv)
            
            for i in range(self.num_iterations):
                x_adv.requires_grad_(True)
                
                # Random transform for diversity
                if np.random.random() > 0.5:
                    # Random resize
                    scale = np.random.uniform(0.9, 1.1)
                    new_size = int(x_adv.shape[2] * scale)
                    x_input = F.interpolate(x_adv, size=new_size, mode='bilinear', align_corners=False)
                    x_input = F.interpolate(x_input, size=x_adv.shape[2], mode='bilinear', align_corners=False)
                else:
                    x_input = x_adv
                
                # Forward
                _, features_adv = self.model(self.preprocess(x_input))
                
                with torch.no_grad():
                    _, features_orig = self.model(self.preprocess(x_orig))
                
                loss = self.compute_feature_loss(features_adv, features_orig)
                
                self.model.zero_grad()
                loss.backward()
                
                grad = x_adv.grad.data
                grad_norm = grad / (torch.abs(grad).mean(dim=[1,2,3], keepdim=True) + 1e-10)
                momentum_grad = self.momentum * momentum_grad + grad_norm
                
                x_adv = x_adv.detach() + self.alpha * momentum_grad.sign()
                perturbation = torch.clamp(x_adv - x_orig, -self.epsilon, self.epsilon)
                x_adv = torch.clamp(x_orig + perturbation, 0, 1)
            
            return x_adv.detach()
        
        def attack(self, image: np.ndarray) -> tuple:
            """
            Main attack function.
            """
            start_time = time.time()
            
            h, w = image.shape[:2]
            
            # Convert to tensor [0, 1]
            img_tensor = torch.from_numpy(image).float().permute(2, 0, 1).unsqueeze(0) / 255.0
            img_tensor = img_tensor.to(self.device)
            
            # Resize if too large (GPU memory)
            max_size = 1024
            if max(h, w) > max_size:
                scale = max_size / max(h, w)
                new_h, new_w = int(h * scale), int(w * scale)
                img_tensor = F.interpolate(img_tensor, size=(new_h, new_w), mode='bilinear', align_corners=False)
            
            # Apply attack (combine MI-FGSM and DI-FGSM for maximum effect)
            adv_tensor = self.mi_fgsm_attack(img_tensor)
            adv_tensor = self.diverse_input_attack(adv_tensor)
            
            # Resize back if needed
            if max(h, w) > max_size:
                adv_tensor = F.interpolate(adv_tensor, size=(h, w), mode='bilinear', align_corners=False)
            
            # Convert back to numpy
            adv_image = (adv_tensor.squeeze(0).permute(1, 2, 0).cpu().numpy() * 255).astype(np.uint8)
            
            processing_time = time.time() - start_time
            
            # Compute perturbation stats
            perturbation = np.abs(image.astype(float) - adv_image.astype(float))
            
            stats = {
                'processing_time': processing_time,
                'avg_perturbation': np.mean(perturbation),
                'max_perturbation': np.max(perturbation),
                'epsilon': self.epsilon * 255,
                'iterations': self.num_iterations,
                'method': 'MI-FGSM + DI-FGSM (Transferable)'
            }
            
            return adv_image, stats


# ============================================================================
# FALLBACK (NumPy only) - Si no hay PyTorch
# ============================================================================

class FallbackAttacker:
    """Fallback when PyTorch is not available."""
    
    def __init__(self, strength: float = 0.5):
        self.strength = strength
        
    def attack(self, image: np.ndarray) -> tuple:
        from scipy.fftpack import dct, idct
        from scipy.ndimage import gaussian_filter
        
        start_time = time.time()
        h, w = image.shape[:2]
        
        protected = image.copy().astype(np.float32)
        magnitude = 10 + 20 * self.strength
        
        for c in range(3):
            channel = protected[:,:,c]
            f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
            
            # Random poison
            poison = np.random.randn(h, w) * magnitude
            freq_mask = np.zeros((h, w))
            freq_mask[1:h//2, 1:w//2] = 1
            f += poison * freq_mask
            
            protected[:,:,c] = idct(idct(f.T, norm='ortho').T, norm='ortho')
        
        # Add FGSM-like noise
        fgsm = np.random.choice([-1, 1], size=(h, w, 3)) * self.strength * 8
        protected += fgsm
        
        result = np.clip(protected, 0, 255).astype(np.uint8)
        
        stats = {
            'processing_time': time.time() - start_time,
            'avg_perturbation': np.mean(np.abs(image.astype(float) - result.astype(float))),
            'method': 'Fallback (NumPy DCT + FGSM)'
        }
        
        return result, stats


# ============================================================================
# MAIN ENGINE
# ============================================================================

class AIShieldV5:
    """
    AI vs AI: True Adversarial Attack
    
    Uses a neural network to compute gradients and generate
    adversarial perturbations that transfer to other models.
    """
    
    def __init__(self, strength: float = 0.5):
        self.strength = strength
        
        if TORCH_AVAILABLE:
            self.attacker = AdversarialAttacker(strength)
            self.mode = "NEURAL NETWORK ATTACK"
        else:
            self.attacker = FallbackAttacker(strength)
            self.mode = "FALLBACK (install PyTorch for real attack)"
    
    def protect(self, image: np.ndarray) -> tuple:
        # Ensure RGB
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        
        return self.attacker.attack(image)


# ============================================================================
# GRADIO INTERFACE
# ============================================================================

def create_interface():
    css = """
    .gradio-container { background: linear-gradient(135deg, #0a0a15 0%, #1a0a20 100%) !important; }
    .header { background: linear-gradient(90deg, #9333ea 0%, #7c3aed 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; margin-bottom: 1rem; }
    .info { background: rgba(147, 51, 234, 0.15); border: 1px solid rgba(147, 51, 234, 0.4);
            border-radius: 10px; padding: 1rem; margin: 0.5rem 0; color: rgba(255,255,255,0.9); }
    .status { background: linear-gradient(135deg, #10b981 0%, #059669 100%); color: white;
              padding: 1rem; border-radius: 10px; text-align: center; font-weight: 600; }
    """
    
    def process(img, strength):
        if img is None:
            return None, None, "<div style='color:#888;text-align:center;'>Esperando imagen...</div>"
        
        engine = AIShieldV5(strength)
        protected, stats = engine.protect(img)
        
        # Save
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "ai_shield_v5.png")
        pil.save(path, "PNG")
        
        stats['file_size'] = os.path.getsize(path) / (1024*1024)
        
        html = f"""
        <div class="status">🧠 {engine.mode}</div>
        <div class="info" style="margin-top:1rem;">
            <b>Método:</b> {stats.get('method', 'N/A')}<br>
            <b>Tiempo:</b> {stats['processing_time']:.2f}s<br>
            <b>Perturbación promedio:</b> {stats['avg_perturbation']:.2f}<br>
            <b>Epsilon (ε):</b> {stats.get('epsilon', 'N/A')}<br>
            <b>Iteraciones:</b> {stats.get('iterations', 'N/A')}<br>
            <b>Tamaño:</b> {stats['file_size']:.2f} MB
        </div>
        """
        return protected, path, html
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="purple")) as demo:
        
        gr.HTML("""
        <div class="header">
            <h1 style="color:white;margin:0;">🧠 AI-Shield v5.0: TRUE AI vs AI</h1>
            <p style="color:rgba(255,255,255,0.9);margin:0.5rem 0 0 0;">
                Uses neural network gradients for REAL adversarial attacks
            </p>
        </div>
        """)
        
        mode_text = "✓ PyTorch detectado - Ataque neuronal activo" if TORCH_AVAILABLE else "⚠️ PyTorch no encontrado - pip install torch torchvision"
        mode_color = "#10b981" if TORCH_AVAILABLE else "#ef4444"
        
        gr.HTML(f"""
        <div class="info">
            <div style="color:{mode_color};font-weight:600;">{mode_text}</div>
            <div style="margin-top:0.5rem;font-size:0.9rem;">
                <b>Cómo funciona:</b> Usa ResNet18 como modelo sustituto. 
                Calcula gradientes adversariales reales (MI-FGSM + DI-FGSM) que 
                corrompen las features de la imagen. Estos ataques <b>transfieren</b> 
                a otros modelos como CLIP, Stable Diffusion VAE, y posiblemente Grok.
            </div>
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                input_img = gr.Image(type="numpy", label="📤 Imagen Original")
                strength = gr.Slider(0.1, 1.0, value=0.7, label="⚡ Intensidad (mayor = más fuerte)")
                btn = gr.Button("🧠 GENERAR ATAQUE ADVERSARIAL", variant="primary", size="lg")
            
            with gr.Column():
                output_img = gr.Image(type="numpy", label="🔒 Imagen Protegida")
                download = gr.File(label="📥 Descargar PNG")
                status = gr.HTML()
        
        gr.HTML("""
        <div style="text-align:center;color:rgba(255,255,255,0.5);margin-top:1rem;font-size:0.85rem;">
            v5.0 - MI-FGSM + DI-FGSM | ResNet18 Surrogate | Transferable Adversarial Examples
        </div>
        """)
        
        btn.click(process, [input_img, strength], [output_img, download, status])
        input_img.change(process, [input_img, strength], [output_img, download, status])
    
    return demo


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║              AI-SHIELD v5.0: TRUE AI vs AI ATTACK                ║
    ╠══════════════════════════════════════════════════════════════════╣
    ║  Method: Gradient-based adversarial perturbations                ║
    ║  • MI-FGSM (Momentum Iterative FGSM)                            ║
    ║  • DI-FGSM (Diverse Input FGSM)                                 ║
    ║  • Feature-level attack (intermediate layers)                   ║
    ║  • Transferable to other neural networks                        ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)
    
    if not TORCH_AVAILABLE:
        print("\n⚠️  PyTorch no instalado. Ejecuta:")
        print("    pip install torch torchvision")
        print("\n    Continuando en modo fallback...\n")
    
    demo = create_interface()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
