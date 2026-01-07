"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD FINAL: FEATURE-LEVEL ADVERSARIAL ATTACK                  ║
║                                                                              ║
║  Based on user's elegant FGSM approach, improved to:                         ║
║  1. Attack FEATURES not classification (diffusion models use encoders)      ║
║  2. Use iterative attack (more transferable)                                ║
║  3. Target multiple layers (like CLIP/VAE encoders do)                      ║
║                                                                              ║
║  This is the CORRECT way to attack diffusion models.                        ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import transforms, models
from PIL import Image
import numpy as np
import gradio as gr
import tempfile
import os
import time


class FeatureLevelAttacker:
    """
    Attacks image FEATURES, not classification.
    
    Why features matter:
    - Diffusion models use CLIP/VAE encoders
    - These encoders extract FEATURES, not class labels
    - Corrupting features = corrupting what AI "sees"
    """
    
    def __init__(self, intensity: float = 0.03, iterations: int = 10, device: str = None):
        self.intensity = intensity  # epsilon = intensity
        self.iterations = iterations
        self.alpha = intensity / iterations * 1.5  # step size
        self.momentum = 0.9
        
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        
        # Use ResNet50 but hook into FEATURES, not classification head
        self.model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT).eval().to(self.device)
        
        # Store intermediate features
        self.features = {}
        
        # Hook intermediate layers (this is what CLIP-like encoders use)
        self.model.layer2.register_forward_hook(self._hook('layer2'))
        self.model.layer3.register_forward_hook(self._hook('layer3'))
        self.model.layer4.register_forward_hook(self._hook('layer4'))
        
        # Preprocessing (ImageNet normalization)
        self.normalize = transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )
        
    def _hook(self, name):
        def fn(module, input, output):
            self.features[name] = output
        return fn
    
    def _get_features(self, x):
        """Forward pass and return features from all hooked layers."""
        self.features = {}
        _ = self.model(self.normalize(x))
        return self.features.copy()
    
    def _feature_corruption_loss(self, features_adv, features_orig):
        """
        Loss that MAXIMIZES feature difference.
        
        We want to corrupt features, so we NEGATE the similarity.
        """
        loss = 0
        for key in features_adv:
            f_adv = features_adv[key]
            f_orig = features_orig[key]
            
            # Maximize L2 distance (negative MSE = maximize difference)
            loss -= F.mse_loss(f_adv, f_orig)
            
            # Also corrupt feature statistics (mean, std)
            # This attacks how the encoder "summarizes" the image
            loss -= F.mse_loss(f_adv.mean(dim=[2,3]), f_orig.mean(dim=[2,3])) * 0.3
            loss -= F.mse_loss(f_adv.std(dim=[2,3]), f_orig.std(dim=[2,3])) * 0.3
        
        return loss
    
    def attack(self, image: np.ndarray) -> tuple:
        """
        Apply feature-level adversarial attack.
        
        Uses MI-FGSM (Momentum Iterative FGSM) for transferability.
        """
        start_time = time.time()
        
        h, w = image.shape[:2]
        
        # Convert to tensor [0, 1]
        img_tensor = torch.from_numpy(image).float().permute(2, 0, 1).unsqueeze(0) / 255.0
        img_tensor = img_tensor.to(self.device)
        
        # Resize if needed (GPU memory)
        original_size = (h, w)
        max_size = 768
        if max(h, w) > max_size:
            scale = max_size / max(h, w)
            new_size = (int(h * scale), int(w * scale))
            img_tensor = F.interpolate(img_tensor, size=new_size, mode='bilinear', align_corners=False)
        
        # Get original features (target to corrupt)
        with torch.no_grad():
            features_orig = self._get_features(img_tensor)
            # Detach all
            features_orig = {k: v.detach() for k, v in features_orig.items()}
        
        # Initialize adversarial image
        x_adv = img_tensor.clone().detach()
        x_orig = img_tensor.clone().detach()
        
        # Momentum buffer
        momentum = torch.zeros_like(x_adv)
        
        # Iterative attack (MI-FGSM)
        for i in range(self.iterations):
            x_adv.requires_grad_(True)
            
            # Get adversarial features
            features_adv = self._get_features(x_adv)
            
            # Compute loss (we want to MAXIMIZE feature difference)
            loss = self._feature_corruption_loss(features_adv, features_orig)
            
            # Backward
            self.model.zero_grad()
            loss.backward()
            
            # Get gradient
            grad = x_adv.grad.data
            
            # Normalize gradient (L1)
            grad_norm = grad / (torch.abs(grad).mean(dim=[1,2,3], keepdim=True) + 1e-10)
            
            # Update momentum
            momentum = self.momentum * momentum + grad_norm
            
            # FGSM step with momentum
            x_adv = x_adv.detach() + self.alpha * momentum.sign()
            
            # Project to epsilon ball
            perturbation = torch.clamp(x_adv - x_orig, -self.intensity, self.intensity)
            x_adv = torch.clamp(x_orig + perturbation, 0, 1)
        
        # Resize back
        if max(original_size) > max_size:
            x_adv = F.interpolate(x_adv, size=original_size, mode='bilinear', align_corners=False)
        
        # Convert to numpy
        adv_image = (x_adv.squeeze(0).permute(1, 2, 0).cpu().numpy() * 255).astype(np.uint8)
        
        # Stats
        processing_time = time.time() - start_time
        perturbation_applied = np.abs(image.astype(float) - adv_image.astype(float))
        
        stats = {
            'time': processing_time,
            'avg_perturbation': np.mean(perturbation_applied),
            'max_perturbation': np.max(perturbation_applied),
            'epsilon': self.intensity * 255,
            'iterations': self.iterations,
            'invisible': np.mean(perturbation_applied) < 10  # Less than 10/255 is invisible
        }
        
        return adv_image, stats


# ============================================================================
# GRADIO INTERFACE
# ============================================================================

def create_interface():
    css = """
    .gradio-container { background: linear-gradient(135deg, #0f0f1a 0%, #1a1025 100%) !important; }
    .header { background: linear-gradient(90deg, #ec4899 0%, #8b5cf6 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; margin-bottom: 1rem; }
    """
    
    attacker = None
    
    def process(img, intensity, iterations):
        nonlocal attacker
        
        if img is None:
            return None, None, "⏳ Esperando imagen..."
        
        # Recreate attacker if params changed
        if attacker is None or attacker.intensity != intensity or attacker.iterations != iterations:
            attacker = FeatureLevelAttacker(intensity=intensity, iterations=int(iterations))
        
        protected, stats = attacker.attack(img)
        
        # Save
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "ai_shield_final.png")
        pil.save(path, "PNG")
        
        status = f"""
        <div style="background: linear-gradient(135deg, #10b981, #059669); color: white; 
                    padding: 1rem; border-radius: 10px; text-align: center; font-weight: 600;">
            🧠 FEATURE-LEVEL ATTACK APPLIED
        </div>
        <div style="background: rgba(255,255,255,0.05); padding: 1rem; border-radius: 10px; 
                    margin-top: 0.5rem; color: rgba(255,255,255,0.9); font-size: 0.9rem;">
            <b>⏱️ Tiempo:</b> {stats['time']:.2f}s<br>
            <b>📊 Perturbación promedio:</b> {stats['avg_perturbation']:.2f}/255<br>
            <b>📈 Perturbación máxima:</b> {stats['max_perturbation']:.2f}/255<br>
            <b>ε (epsilon):</b> {stats['epsilon']:.1f}/255<br>
            <b>🔄 Iteraciones:</b> {stats['iterations']}<br>
            <b>👁️ Invisible:</b> {'✅ Sí' if stats['invisible'] else '⚠️ Posiblemente visible'}
        </div>
        """
        
        return protected, path, status
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="pink", neutral_hue="slate")) as demo:
        
        gr.HTML("""
        <div class="header">
            <h1 style="color: white; margin: 0;">🧠 AI-Shield: Feature-Level Attack</h1>
            <p style="color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0;">
                Attacks what AI SEES, not what it classifies
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div style="background: rgba(139, 92, 246, 0.15); border: 1px solid rgba(139, 92, 246, 0.4);
                    border-radius: 10px; padding: 1rem; margin-bottom: 1rem; color: rgba(255,255,255,0.9);">
            <b>¿Por qué funciona?</b><br>
            Los modelos de difusión usan encoders (CLIP/VAE) que extraen <b>features</b>, no clases.
            Este ataque corrompe las features intermedias de ResNet, que son similares a las de 
            CLIP/VAE. El ataque <b>transfiere</b> a otros modelos.
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                input_img = gr.Image(type="numpy", label="📤 Imagen Original")
                
                intensity = gr.Slider(0.01, 0.1, value=0.03, step=0.005,
                    label="⚡ Intensidad (ε/epsilon)",
                    info="0.02-0.04 = invisible, 0.05+ = posiblemente visible")
                
                iterations = gr.Slider(5, 30, value=15, step=1,
                    label="🔄 Iteraciones", 
                    info="Más = más fuerte pero más lento")
                
                btn = gr.Button("🧠 APLICAR ATAQUE", variant="primary", size="lg")
            
            with gr.Column():
                output_img = gr.Image(type="numpy", label="🔒 Imagen Protegida")
                download = gr.File(label="📥 Descargar PNG (Lossless)")
                status = gr.HTML()
        
        with gr.Row():
            gr.Image(type="numpy", label="Original", interactive=False)
            gr.Image(type="numpy", label="Protegida", interactive=False)
        
        gr.HTML("""
        <div style="text-align: center; color: rgba(255,255,255,0.5); margin-top: 1rem;">
            Feature-Level MI-FGSM | ResNet50 Surrogate | Intermediate Layer Attack
        </div>
        """)
        
        btn.click(process, [input_img, intensity, iterations], [output_img, download, status])
        input_img.change(process, [input_img, intensity, iterations], [output_img, download, status])
    
    return demo


if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║         AI-SHIELD: FEATURE-LEVEL ADVERSARIAL ATTACK           ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  ✓ Attacks FEATURES not classification                       ║
    ║  ✓ Uses MI-FGSM (iterative, transferable)                    ║
    ║  ✓ Targets intermediate layers (layer2, layer3, layer4)      ║
    ║  ✓ Corrupts feature statistics (mean, std)                   ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_interface()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
