"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD v7.0: MAXIMUM PROTECTION + PERCEPTUAL HIDING             ║
║                                                                              ║
║  STRATEGY: Nuclear-level attack HIDDEN in image textures                    ║
║                                                                              ║
║  - Very high epsilon (0.06-0.12)                                            ║
║  - Perceptual masking (more noise in textures, less in flat areas)          ║
║  - Combined: Neural attack + DCT attack + Texture injection                 ║
║  - 40+ iterations for maximum corruption                                    ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import transforms, models
from PIL import Image
import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter, uniform_filter, sobel
import gradio as gr
import tempfile
import os
import time


class PerceptualMask:
    """
    Computes where noise can be hidden without being visible.
    High values = can add MORE noise (textured areas)
    Low values = should add LESS noise (flat areas)
    """
    
    @staticmethod
    def compute(image: np.ndarray) -> np.ndarray:
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        
        # Texture detection (local variance)
        local_mean = uniform_filter(gray, size=7)
        local_sqr = uniform_filter(gray**2, size=7)
        variance = np.sqrt(np.clip(local_sqr - local_mean**2, 0, None))
        texture = variance / (variance.max() + 1e-10)
        
        # Edge detection (noise hides well near edges)
        edges = np.sqrt(sobel(gray, 0)**2 + sobel(gray, 1)**2)
        edges = edges / (edges.max() + 1e-10)
        
        # Combine
        mask = texture * 0.6 + edges * 0.4
        
        # Scale to range [0.4, 1.0] - minimum 40% noise everywhere
        mask = 0.4 + 0.6 * mask
        
        return gaussian_filter(mask, sigma=3)


class NuclearAttacker:
    """
    Maximum strength adversarial attack with perceptual hiding.
    """
    
    def __init__(self, intensity: float = 0.08, iterations: int = 40, device: str = None):
        self.intensity = intensity  # High epsilon
        self.iterations = iterations
        self.alpha = intensity / iterations * 2.0  # Aggressive step
        self.momentum = 0.95  # High momentum
        
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        
        # ResNet50 surrogate
        self.model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT).eval().to(self.device)
        
        # Hook ALL layers including early ones
        self.features = {}
        self.model.conv1.register_forward_hook(self._hook('conv1'))
        self.model.layer1.register_forward_hook(self._hook('layer1'))
        self.model.layer2.register_forward_hook(self._hook('layer2'))
        self.model.layer3.register_forward_hook(self._hook('layer3'))
        self.model.layer4.register_forward_hook(self._hook('layer4'))
        
        self.normalize = transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )
        
    def _hook(self, name):
        def fn(module, input, output):
            self.features[name] = output
        return fn
    
    def _get_features(self, x):
        self.features = {}
        _ = self.model(self.normalize(x))
        return {k: v.clone() for k, v in self.features.items()}
    
    def _aggressive_loss(self, f_adv, f_orig):
        """Maximum feature corruption loss."""
        loss = 0
        
        # Weight early layers MORE (they affect more downstream)
        weights = {'conv1': 2.0, 'layer1': 1.5, 'layer2': 1.2, 'layer3': 1.0, 'layer4': 0.8}
        
        for key in f_adv:
            adv = f_adv[key]
            orig = f_orig[key]
            w = weights.get(key, 1.0)
            
            # Global corruption
            loss -= F.mse_loss(adv, orig) * w
            
            # Per-location corruption
            loss -= F.mse_loss(adv.flatten(), orig.flatten()) * w * 0.5
            
            # Statistics corruption
            loss -= F.mse_loss(adv.mean(dim=[2,3]), orig.mean(dim=[2,3])) * w * 0.3
            loss -= F.mse_loss(adv.std(dim=[2,3]), orig.std(dim=[2,3])) * w * 0.3
            
            # Gradient corruption (attacks edge detection)
            if adv.shape[2] > 4 and adv.shape[3] > 4:
                grad_adv = adv[:,:,1:,:] - adv[:,:,:-1,:]
                grad_orig = orig[:,:,1:,:] - orig[:,:,:-1,:]
                loss -= F.mse_loss(grad_adv, grad_orig) * w * 0.2
        
        return loss
    
    def neural_attack(self, img_tensor: torch.Tensor) -> torch.Tensor:
        """MI-FGSM + DI-FGSM nuclear attack."""
        
        with torch.no_grad():
            f_orig = self._get_features(img_tensor)
            f_orig = {k: v.detach() for k, v in f_orig.items()}
        
        x_adv = img_tensor.clone().detach()
        x_orig = img_tensor.clone().detach()
        momentum = torch.zeros_like(x_adv)
        
        for i in range(self.iterations):
            x_adv.requires_grad_(True)
            
            # DI-FGSM: Random transforms
            if i % 2 == 0:
                scale = np.random.uniform(0.85, 1.15)
                h, w = x_adv.shape[2], x_adv.shape[3]
                x_input = F.interpolate(x_adv, scale_factor=scale, mode='bilinear', align_corners=False)
                x_input = F.interpolate(x_input, size=(h, w), mode='bilinear', align_corners=False)
            else:
                x_input = x_adv
            
            # Random noise injection for robustness
            if i % 3 == 0:
                x_input = x_input + torch.randn_like(x_input) * 0.01
            
            f_adv = self._get_features(x_input)
            loss = self._aggressive_loss(f_adv, f_orig)
            
            self.model.zero_grad()
            loss.backward()
            
            grad = x_adv.grad.data
            grad_norm = grad / (torch.abs(grad).mean(dim=[1,2,3], keepdim=True) + 1e-10)
            
            momentum = self.momentum * momentum + grad_norm
            x_adv = x_adv.detach() + self.alpha * momentum.sign()
            
            pert = torch.clamp(x_adv - x_orig, -self.intensity, self.intensity)
            x_adv = torch.clamp(x_orig + pert, 0, 1)
        
        return x_adv.detach()
    
    def dct_attack(self, image: np.ndarray, strength: float) -> np.ndarray:
        """Additional DCT domain attack."""
        h, w = image.shape[:2]
        result = image.copy().astype(np.float32)
        
        magnitude = 15 + 30 * strength
        
        for c in range(3):
            channel = result[:,:,c]
            f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
            
            # Randomized poison
            poison = np.random.randn(h, w) * magnitude
            
            # Focus on problematic frequencies
            freq_mask = np.zeros((h, w))
            freq_mask[2:h//2, 2:w//2] = 1
            freq_mask = gaussian_filter(freq_mask, sigma=5)
            
            f += poison * freq_mask
            result[:,:,c] = idct(idct(f.T, norm='ortho').T, norm='ortho')
        
        return result
    
    def attack(self, image: np.ndarray) -> tuple:
        """Full attack pipeline."""
        start = time.time()
        h, w = image.shape[:2]
        
        # Compute perceptual mask
        perceptual_mask = PerceptualMask.compute(image)
        
        # Convert to tensor
        img = torch.from_numpy(image).float().permute(2,0,1).unsqueeze(0) / 255.0
        img = img.to(self.device)
        
        # Resize if needed
        orig_size = (h, w)
        max_size = 768
        scale_applied = False
        if max(h, w) > max_size:
            scale = max_size / max(h, w)
            img = F.interpolate(img, size=(int(h*scale), int(w*scale)), mode='bilinear', align_corners=False)
            scale_applied = True
        
        # ATTACK 1: Neural network MI-FGSM + DI-FGSM
        adv_tensor = self.neural_attack(img)
        
        # Resize back
        if scale_applied:
            adv_tensor = F.interpolate(adv_tensor, size=orig_size, mode='bilinear', align_corners=False)
        
        # Convert to numpy
        adv_image = (adv_tensor.squeeze(0).permute(1,2,0).cpu().numpy() * 255).astype(np.float32)
        
        # ATTACK 2: DCT domain attack
        adv_image = self.dct_attack(adv_image, self.intensity * 2)
        
        # ATTACK 3: Texture injection (disrupts texture generation)
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        texture_noise = np.sin(x * 0.4) * np.cos(y * 0.5) * 3 * self.intensity * 100
        texture_noise += np.sin(x * 0.2 + y * 0.3) * 2 * self.intensity * 100
        
        # Apply with perceptual masking
        for c in range(3):
            noise_c = texture_noise * perceptual_mask
            adv_image[:,:,c] += noise_c
        
        # Final clip
        result = np.clip(adv_image, 0, 255).astype(np.uint8)
        
        # Stats
        diff = np.abs(image.astype(float) - result.astype(float))
        stats = {
            'time': time.time() - start,
            'avg_pert': np.mean(diff),
            'max_pert': np.max(diff),
            'epsilon': self.intensity * 255,
            'iterations': self.iterations,
            'attacks': 'Neural(MI-FGSM+DI-FGSM) + DCT + Texture'
        }
        
        return result, stats


# ============================================================================
# GRADIO
# ============================================================================

def create_demo():
    css = """
    .gradio-container { background: linear-gradient(135deg, #1a0a0a 0%, #2a1020 100%) !important; }
    .header { background: linear-gradient(90deg, #dc2626 0%, #991b1b 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; }
    """
    
    attacker = None
    
    def process(img, intensity, iterations):
        nonlocal attacker
        if img is None:
            return None, None, "Esperando..."
        
        attacker = NuclearAttacker(intensity=intensity, iterations=int(iterations))
        protected, stats = attacker.attack(img)
        
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "shield_v7_nuclear.png")
        pil.save(path, "PNG")
        
        html = f"""
        <div style="background:linear-gradient(90deg,#dc2626,#991b1b);color:white;padding:1rem;
                    border-radius:10px;text-align:center;font-weight:600;">
            ☢️ PROTECCIÓN NUCLEAR APLICADA
        </div>
        <div style="background:rgba(255,255,255,0.05);padding:1rem;border-radius:10px;margin-top:0.5rem;
                    color:rgba(255,255,255,0.9);font-size:0.9rem;">
            <b>⏱️ Tiempo:</b> {stats['time']:.2f}s<br>
            <b>📊 Perturbación:</b> {stats['avg_pert']:.1f}/255 (avg)<br>
            <b>📈 Máximo:</b> {stats['max_pert']:.1f}/255<br>
            <b>ε:</b> {stats['epsilon']:.1f}/255 | <b>Iter:</b> {stats['iterations']}<br>
            <b>Ataques:</b> {stats['attacks']}<br>
            <b>Ocultamiento:</b> Perceptual masking (más ruido en texturas)
        </div>
        """
        return protected, path, html
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="red")) as demo:
        gr.HTML("""
        <div class="header">
            <h1 style="color:white;margin:0;">☢️ AI-Shield v7.0: Nuclear Protection</h1>
            <p style="color:rgba(255,255,255,0.9);margin:0.5rem 0 0 0;">
                Máxima protección con ocultamiento perceptual
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div style="background:rgba(220,38,38,0.15);border:1px solid rgba(220,38,38,0.4);
                    border-radius:10px;padding:1rem;margin:1rem 0;color:rgba(255,255,255,0.9);">
            <b>⚠️ Modo Nuclear:</b> Combina 3 ataques simultáneos:<br>
            1. MI-FGSM + DI-FGSM neuronal (40+ iteraciones)<br>
            2. DCT frequency poisoning<br>
            3. Texture pattern injection<br><br>
            El ruido se OCULTA en áreas texturizadas de la imagen.
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                img_in = gr.Image(type="numpy", label="📤 Imagen Original")
                intensity = gr.Slider(0.04, 0.15, value=0.08, step=0.01,
                    label="☢️ Intensidad Nuclear",
                    info="0.06-0.10 = máxima protección semi-visible")
                iters = gr.Slider(20, 60, value=40, step=5,
                    label="🔄 Iteraciones",
                    info="40+ recomendado para máxima efectividad")
                btn = gr.Button("☢️ ACTIVAR PROTECCIÓN NUCLEAR", variant="primary", size="lg")
            
            with gr.Column():
                img_out = gr.Image(type="numpy", label="🔒 Imagen Protegida")
                download = gr.File(label="📥 Descargar PNG")
                status = gr.HTML()
        
        btn.click(process, [img_in, intensity, iters], [img_out, download, status])
        img_in.change(process, [img_in, intensity, iters], [img_out, download, status])
    
    return demo


if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║           AI-SHIELD v7.0: NUCLEAR PROTECTION                  ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  ☢️ Combined attacks:                                         ║
    ║  • MI-FGSM + DI-FGSM (neural, 40+ iterations)                ║
    ║  • DCT frequency poisoning (mid-band attack)                 ║
    ║  • Texture pattern injection (fabric disruption)             ║
    ║  • Perceptual masking (hides noise in textures)              ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_demo()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
