"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD v6.0: FULL IMAGE PROTECTION                              ║
║                                                                              ║
║  Based on v5 success - now protects ENTIRE image, not just center           ║
║  Uses: MI-FGSM + DI-FGSM + Feature-Level Attack                             ║
║  No center-weighting - uniform protection across all subjects               ║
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


class FullImageAttacker:
    """
    Applies adversarial attack to ENTIRE image uniformly.
    No center-weighting - all subjects get equal protection.
    """
    
    def __init__(self, intensity: float = 0.03, iterations: int = 20, device: str = None):
        self.intensity = intensity
        self.iterations = iterations
        self.alpha = intensity / iterations * 1.8  # Slightly higher step
        self.momentum = 0.9
        
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        
        # ResNet50 as surrogate
        self.model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT).eval().to(self.device)
        
        # Hook all important layers
        self.features = {}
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
    
    def _feature_loss(self, f_adv, f_orig):
        """
        Maximize feature corruption across ALL spatial locations.
        No center weighting - uniform attack.
        """
        loss = 0
        for key in f_adv:
            adv = f_adv[key]
            orig = f_orig[key]
            
            # Global feature difference
            loss -= F.mse_loss(adv, orig) * 2.0
            
            # Per-location feature difference (ensures all areas attacked)
            B, C, H, W = adv.shape
            adv_flat = adv.view(B, C, -1)
            orig_flat = orig.view(B, C, -1)
            loss -= F.mse_loss(adv_flat, orig_flat)
            
            # Statistics
            loss -= F.mse_loss(adv.mean(dim=[2,3]), orig.mean(dim=[2,3])) * 0.5
            loss -= F.mse_loss(adv.std(dim=[2,3]), orig.std(dim=[2,3])) * 0.5
        
        return loss
    
    def attack(self, image: np.ndarray) -> tuple:
        """MI-FGSM + DI-FGSM attack on full image."""
        start = time.time()
        h, w = image.shape[:2]
        
        # To tensor
        img = torch.from_numpy(image).float().permute(2,0,1).unsqueeze(0) / 255.0
        img = img.to(self.device)
        
        # Resize if too large
        orig_size = (h, w)
        max_size = 800
        if max(h, w) > max_size:
            scale = max_size / max(h, w)
            img = F.interpolate(img, size=(int(h*scale), int(w*scale)), mode='bilinear', align_corners=False)
        
        # Get original features
        with torch.no_grad():
            f_orig = self._get_features(img)
            f_orig = {k: v.detach() for k, v in f_orig.items()}
        
        x_adv = img.clone().detach()
        x_orig = img.clone().detach()
        momentum = torch.zeros_like(x_adv)
        
        for i in range(self.iterations):
            x_adv.requires_grad_(True)
            
            # DI-FGSM: Random transform for diversity
            if i % 2 == 0:
                scale = np.random.uniform(0.9, 1.1)
                new_h = int(x_adv.shape[2] * scale)
                new_w = int(x_adv.shape[3] * scale)
                x_input = F.interpolate(x_adv, size=(new_h, new_w), mode='bilinear', align_corners=False)
                x_input = F.interpolate(x_input, size=(x_adv.shape[2], x_adv.shape[3]), mode='bilinear', align_corners=False)
            else:
                x_input = x_adv
            
            # Get features and compute loss
            f_adv = self._get_features(x_input)
            loss = self._feature_loss(f_adv, f_orig)
            
            self.model.zero_grad()
            loss.backward()
            
            grad = x_adv.grad.data
            grad_norm = grad / (torch.abs(grad).mean(dim=[1,2,3], keepdim=True) + 1e-10)
            
            momentum = self.momentum * momentum + grad_norm
            x_adv = x_adv.detach() + self.alpha * momentum.sign()
            
            pert = torch.clamp(x_adv - x_orig, -self.intensity, self.intensity)
            x_adv = torch.clamp(x_orig + pert, 0, 1)
        
        # Resize back
        if max(orig_size) > max_size:
            x_adv = F.interpolate(x_adv, size=orig_size, mode='bilinear', align_corners=False)
        
        result = (x_adv.squeeze(0).permute(1,2,0).cpu().numpy() * 255).astype(np.uint8)
        
        diff = np.abs(image.astype(float) - result.astype(float))
        stats = {
            'time': time.time() - start,
            'avg_pert': np.mean(diff),
            'max_pert': np.max(diff),
            'epsilon': self.intensity * 255,
            'iterations': self.iterations
        }
        
        return result, stats


# ============================================================================
# GRADIO
# ============================================================================

def create_demo():
    css = """
    .gradio-container { background: linear-gradient(135deg, #0a0f1a 0%, #1a1030 100%) !important; }
    .header { background: linear-gradient(90deg, #10b981 0%, #059669 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; }
    """
    
    attacker = None
    
    def process(img, intensity, iterations):
        nonlocal attacker
        if img is None:
            return None, None, "Esperando..."
        
        attacker = FullImageAttacker(intensity=intensity, iterations=int(iterations))
        protected, stats = attacker.attack(img)
        
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "shield_v6.png")
        pil.save(path, "PNG")
        
        html = f"""
        <div style="background:linear-gradient(90deg,#10b981,#059669);color:white;padding:1rem;
                    border-radius:10px;text-align:center;font-weight:600;">
            ✅ PROTECCIÓN COMPLETA APLICADA
        </div>
        <div style="background:rgba(255,255,255,0.05);padding:1rem;border-radius:10px;margin-top:0.5rem;
                    color:rgba(255,255,255,0.9);font-size:0.9rem;">
            <b>Tiempo:</b> {stats['time']:.2f}s<br>
            <b>Perturbación:</b> {stats['avg_pert']:.1f}/255 (avg), {stats['max_pert']:.1f}/255 (max)<br>
            <b>ε:</b> {stats['epsilon']:.1f}/255 | <b>Iter:</b> {stats['iterations']}<br>
            <b>Cobertura:</b> IMAGEN COMPLETA (sin center-weighting)
        </div>
        """
        return protected, path, html
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="green")) as demo:
        gr.HTML("""
        <div class="header">
            <h1 style="color:white;margin:0;">🛡️ AI-Shield v6.0: Full Image Protection</h1>
            <p style="color:rgba(255,255,255,0.9);margin:0.5rem 0 0 0;">
                Protege TODOS los sujetos, no solo el centro
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div style="background:rgba(16,185,129,0.15);border:1px solid rgba(16,185,129,0.4);
                    border-radius:10px;padding:1rem;margin:1rem 0;color:rgba(255,255,255,0.9);">
            <b>✅ Mejora sobre v5:</b> Ataca uniformemente toda la imagen.<br>
            Todos los sujetos reciben la misma protección, sin importar su posición.
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                img_in = gr.Image(type="numpy", label="📤 Imagen Original")
                intensity = gr.Slider(0.02, 0.08, value=0.035, step=0.005,
                    label="⚡ Intensidad (ε)", info="0.03-0.04 = invisible pero efectivo")
                iters = gr.Slider(10, 40, value=20, step=5,
                    label="🔄 Iteraciones", info="20 recomendado")
                btn = gr.Button("🛡️ PROTEGER IMAGEN COMPLETA", variant="primary", size="lg")
            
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
    ║           AI-SHIELD v6.0: FULL IMAGE PROTECTION               ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  ✓ Protects ALL subjects (no center-weighting)               ║
    ║  ✓ MI-FGSM + DI-FGSM (iterative + diverse input)            ║  
    ║  ✓ Attacks 4 feature layers uniformly                        ║
    ║  ✓ Per-location feature corruption                           ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_demo()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
