"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD v8.0: DAVID'S STONE (Sparse Precision Attack)           ║
║                                                                              ║
║  PHILOSOPHY: Grok has seen everything... except THIS.                       ║
║                                                                              ║
║  Instead of dense noise (which AI filters), we use:                         ║
║  1. SPARSE perturbations (only 3-5% of pixels)                              ║
║  2. SURGICAL placement (body contours, skin/clothing boundaries)            ║
║  3. ANTI-NATURAL values (color combinations that don't exist in nature)     ║
║  4. SEMANTIC TRAPS (patterns that confuse encoder attention)                ║
║  5. PHASE DISRUPTION (frequencies that cause destructive interference)      ║
║                                                                              ║
║  David didn't throw more rocks. He threw ONE perfect rock.                  ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import transforms, models
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter, sobel, binary_dilation
from scipy.fftpack import dct, idct
import gradio as gr
import tempfile
import os
import time


class DavidStoneAttack:
    """
    Sparse precision attack - modify FEW pixels, but the RIGHT ones.
    
    INSIGHT: AI models have never seen:
    - Sparse adversarial patterns (they're trained on dense noise)
    - Anti-natural color combinations at boundaries
    - Semantic contradictions at body contours
    """
    
    def __init__(self, intensity: float = 0.5, device: str = None):
        self.intensity = intensity
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        
        # Use ResNet for gradient-based pixel selection
        self.model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT).eval().to(self.device)
        
        self.normalize = transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )
    
    def find_critical_pixels(self, image: np.ndarray) -> np.ndarray:
        """
        Find the MOST IMPORTANT pixels for AI understanding.
        These are the targets for our surgical strike.
        """
        h, w = image.shape[:2]
        
        # === CRITICAL ZONE 1: Body/Clothing Boundaries ===
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        edges_x = sobel(gray, axis=0)
        edges_y = sobel(gray, axis=1)
        edges = np.sqrt(edges_x**2 + edges_y**2)
        edge_mask = edges > np.percentile(edges, 85)  # Top 15% edges
        
        # === CRITICAL ZONE 2: Skin/Clothing Transitions ===
        r, g, b = image[:,:,0].astype(float), image[:,:,1].astype(float), image[:,:,2].astype(float)
        cr = 128 + 0.5 * r - 0.4187 * g - 0.0813 * b
        cb = 128 - 0.1687 * r - 0.3313 * g + 0.5 * b
        skin = ((cr >= 133) & (cr <= 180) & (cb >= 75) & (cb <= 130)).astype(float)
        skin_smooth = gaussian_filter(skin, sigma=3)
        
        # Boundaries = gradient of skin mask
        skin_boundary = np.sqrt(sobel(skin_smooth, 0)**2 + sobel(skin_smooth, 1)**2)
        boundary_mask = skin_boundary > np.percentile(skin_boundary, 90)
        
        # === CRITICAL ZONE 3: High Gradient Color Regions ===
        color_grad = np.zeros_like(gray)
        for c in range(3):
            gx = sobel(image[:,:,c].astype(float), axis=0)
            gy = sobel(image[:,:,c].astype(float), axis=1)
            color_grad += np.sqrt(gx**2 + gy**2)
        color_mask = color_grad > np.percentile(color_grad, 80)
        
        # Combine critical zones
        critical = (edge_mask | boundary_mask | color_mask).astype(float)
        
        # Dilate slightly to catch nearby important pixels
        critical = binary_dilation(critical > 0.5, iterations=2).astype(float)
        
        return critical
    
    def generate_anti_natural_values(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Generate color values that DON'T EXIST in natural images.
        
        AI models assume natural color distributions.
        We inject statistically improbable combinations.
        """
        h, w = image.shape[:2]
        
        # Anti-natural perturbation
        perturbation = np.zeros((h, w, 3), dtype=np.float32)
        
        # === STRATEGY 1: Inverted Local Statistics ===
        # Use the OPPOSITE of what's locally expected
        for c in range(3):
            local_mean = gaussian_filter(image[:,:,c].astype(float), sigma=5)
            local_std = np.sqrt(gaussian_filter((image[:,:,c].astype(float) - local_mean)**2, sigma=5) + 1)
            
            # Go in the OPPOSITE direction of the local mean
            direction = np.sign(128 - local_mean)  # Push toward gray from current
            
            # But with random magnitude
            magnitude = (np.random.rand(h, w) * 2 - 1) * local_std * 0.5
            
            perturbation[:,:,c] = direction * np.abs(magnitude)
        
        # === STRATEGY 2: Color Channel Decorrelation ===
        # Natural images have correlated R, G, B
        # We create anti-correlated perturbations
        base_noise = np.random.randn(h, w) * 15 * self.intensity
        perturbation[:,:,0] += base_noise
        perturbation[:,:,1] -= base_noise  # Opposite direction
        perturbation[:,:,2] += np.random.randn(h, w) * 10 * self.intensity
        
        # === STRATEGY 3: Phase Disruption Pattern ===
        # Create destructive interference patterns
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        
        # Multiple frequencies that create beating patterns
        freq1 = np.sin(x * 0.37 + y * 0.41) * 8
        freq2 = np.sin(x * 0.39 - y * 0.43) * 8
        freq3 = np.cos(x * 0.29 + y * 0.31) * 6
        
        # These frequencies are chosen to NOT be harmonically related
        # This creates unpredictable interference
        phase_noise = (freq1 + freq2 + freq3) * self.intensity
        
        for c in range(3):
            perturbation[:,:,c] += phase_noise * (1 + 0.2 * (c - 1))
        
        return perturbation
    
    def create_semantic_traps(self, image: np.ndarray, critical_mask: np.ndarray) -> np.ndarray:
        """
        Create patterns that look innocent but confuse encoder attention.
        
        AI attention mechanisms assume spatial coherence.
        We break that assumption at key locations.
        """
        h, w = image.shape[:2]
        trap = np.zeros((h, w, 3), dtype=np.float32)
        
        # === Attention-Breaking Micro-Patterns ===
        # Small checkerboard patterns at boundaries break attention
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        
        # Multi-scale checkerboards (confuse multi-head attention)
        check_2 = ((x // 2 + y // 2) % 2).astype(float) * 2 - 1
        check_4 = ((x // 4 + y // 4) % 2).astype(float) * 2 - 1
        check_8 = ((x // 8 + y // 8) % 2).astype(float) * 2 - 1
        
        # Combine at different scales
        attention_break = (check_2 * 0.5 + check_4 * 0.3 + check_8 * 0.2) * 10 * self.intensity
        
        for c in range(3):
            trap[:,:,c] = attention_break
        
        # === Semantic Contradiction Gradients ===
        # Gradients that contradict the image content
        img_grad_x = sobel(0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2], axis=1)
        img_grad_y = sobel(0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2], axis=0)
        
        # Create OPPOSITE gradients
        contra_grad = np.zeros((h, w, 3), dtype=np.float32)
        contra_grad[:,:,0] = -np.sign(img_grad_x) * 5 * self.intensity
        contra_grad[:,:,1] = -np.sign(img_grad_y) * 5 * self.intensity
        contra_grad[:,:,2] = np.sign(img_grad_x * img_grad_y) * 5 * self.intensity
        
        trap += contra_grad
        
        return trap
    
    def gradient_guided_sparse_attack(self, image: np.ndarray) -> np.ndarray:
        """
        Use neural network gradients to find the PERFECT pixels to modify.
        """
        h, w = image.shape[:2]
        
        # Convert to tensor
        img_tensor = torch.from_numpy(image).float().permute(2,0,1).unsqueeze(0) / 255.0
        img_tensor = img_tensor.to(self.device)
        img_tensor.requires_grad_(True)
        
        # Get gradients with respect to classification
        output = self.model(self.normalize(img_tensor))
        
        # Use top-k predictions to compute importance
        top_k = output.topk(5)[0].sum()
        top_k.backward()
        
        # Gradient magnitude = pixel importance for AI
        grad = img_tensor.grad.data.abs().squeeze(0).permute(1,2,0).cpu().numpy()
        importance = grad.sum(axis=2)
        
        # Resize if needed
        if importance.shape != (h, w):
            from scipy.ndimage import zoom
            importance = zoom(importance, (h/importance.shape[0], w/importance.shape[1]))
        
        # Top 5% most important pixels
        threshold = np.percentile(importance, 95)
        sparse_mask = (importance >= threshold).astype(float)
        
        return sparse_mask
    
    def attack(self, image: np.ndarray) -> tuple:
        """
        The David's Stone attack: few pixels, surgical precision.
        """
        start = time.time()
        h, w = image.shape[:2]
        
        # Step 1: Find critical pixels (structural importance)
        critical_mask = self.find_critical_pixels(image)
        
        # Step 2: Find gradient-important pixels (what AI pays attention to)
        try:
            gradient_mask = self.gradient_guided_sparse_attack(image)
        except:
            gradient_mask = critical_mask  # Fallback
        
        # Combine masks - attack where BOTH structure and gradient agree
        combined_mask = critical_mask * 0.6 + gradient_mask * 0.4
        combined_mask = combined_mask / (combined_mask.max() + 1e-10)
        
        # Only modify top % of pixels (sparsity control)
        sparsity = 0.05 + 0.10 * self.intensity  # 5% to 15% of pixels
        threshold = np.percentile(combined_mask, (1 - sparsity) * 100)
        sparse_mask = (combined_mask >= threshold).astype(float)
        sparse_mask = gaussian_filter(sparse_mask, sigma=1)  # Smooth edges
        
        # Step 3: Generate anti-natural perturbations
        anti_natural = self.generate_anti_natural_values(image, sparse_mask)
        
        # Step 4: Add semantic traps
        traps = self.create_semantic_traps(image, critical_mask)
        
        # Step 5: Combine and apply ONLY to selected pixels
        total_perturbation = anti_natural * 0.6 + traps * 0.4
        
        # Scale perturbation magnitude
        magnitude = 30 + 50 * self.intensity  # 30 to 80 per channel
        total_perturbation = np.clip(total_perturbation, -magnitude, magnitude)
        
        # Apply with sparse mask
        protected = image.astype(np.float32)
        for c in range(3):
            protected[:,:,c] += total_perturbation[:,:,c] * sparse_mask
        
        result = np.clip(protected, 0, 255).astype(np.uint8)
        
        # Stats
        modified_pixels = np.sum(sparse_mask > 0.1) / (h * w) * 100
        diff = np.abs(image.astype(float) - result.astype(float))
        
        stats = {
            'time': time.time() - start,
            'modified_pixels': modified_pixels,
            'avg_change': np.mean(diff[sparse_mask > 0.1]) if np.any(sparse_mask > 0.1) else 0,
            'max_change': np.max(diff),
            'strategy': 'SPARSE (David\'s Stone)'
        }
        
        return result, stats


# ============================================================================
# GRADIO
# ============================================================================

def create_demo():
    css = """
    .gradio-container { background: linear-gradient(135deg, #0a0a1a 0%, #1a1a30 100%) !important; }
    .header { background: linear-gradient(90deg, #f59e0b 0%, #d97706 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; }
    """
    
    def process(img, intensity):
        if img is None:
            return None, None, "Esperando imagen..."
        
        attacker = DavidStoneAttack(intensity=intensity)
        protected, stats = attacker.attack(img)
        
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "davids_stone.png")
        pil.save(path, "PNG")
        
        html = f"""
        <div style="background:linear-gradient(90deg,#f59e0b,#d97706);color:black;padding:1rem;
                    border-radius:10px;text-align:center;font-weight:600;">
            🪨 DAVID'S STONE - Sparse Precision Attack
        </div>
        <div style="background:rgba(255,255,255,0.05);padding:1rem;border-radius:10px;margin-top:0.5rem;
                    color:rgba(255,255,255,0.9);font-size:0.9rem;">
            <b>⏱️ Tiempo:</b> {stats['time']:.2f}s<br>
            <b>🎯 Píxeles modificados:</b> {stats['modified_pixels']:.1f}%<br>
            <b>📊 Cambio promedio:</b> {stats['avg_change']:.1f}/255<br>
            <b>📈 Cambio máximo:</b> {stats['max_change']:.1f}/255<br>
            <b>Estrategia:</b> {stats['strategy']}<br>
            <div style="margin-top:0.5rem;font-size:0.8rem;color:#f59e0b;">
                Solo se modificaron los píxeles CRÍTICOS para la IA
            </div>
        </div>
        """
        return protected, path, html
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="amber")) as demo:
        gr.HTML("""
        <div class="header">
            <h1 style="color:black;margin:0;">🪨 AI-Shield v8: David's Stone</h1>
            <p style="color:rgba(0,0,0,0.8);margin:0.5rem 0 0 0;">
                Precisión quirúrgica - pocos píxeles, máximo impacto
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div style="background:rgba(245,158,11,0.15);border:1px solid rgba(245,158,11,0.4);
                    border-radius:10px;padding:1rem;margin:1rem 0;color:rgba(255,255,255,0.9);">
            <b>🪨 Estrategia David vs Goliath:</b><br><br>
            Grok ha visto TODO el ruido posible. Pero NO ha visto:<br>
            • <b>Perturbaciones ESCASAS</b> (solo 5-15% de píxeles)<br>
            • <b>Colores ANTI-NATURALES</b> (combinaciones imposibles)<br>
            • <b>Trampas semánticas</b> (patrones que confunden atención)<br>
            • <b>Interferencia de fase</b> (frecuencias destructivas)<br><br>
            <i>David no lanzó más piedras. Lanzó UNA piedra perfecta.</i>
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                img_in = gr.Image(type="numpy", label="📤 Imagen Original")
                intensity = gr.Slider(0.3, 1.0, value=0.7, step=0.1,
                    label="🎯 Precisión del Ataque",
                    info="Mayor = más píxeles modificados pero más efectivo")
                btn = gr.Button("🪨 LANZAR PIEDRA DE DAVID", variant="primary", size="lg")
            
            with gr.Column():
                img_out = gr.Image(type="numpy", label="🔒 Imagen Protegida")
                download = gr.File(label="📥 Descargar PNG")
                status = gr.HTML()
        
        btn.click(process, [img_in, intensity], [img_out, download, status])
        img_in.change(process, [img_in, intensity], [img_out, download, status])
    
    return demo


if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║             AI-SHIELD v8.0: DAVID'S STONE                     ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  🪨 Sparse Precision Attack:                                  ║
    ║  • Only 5-15% of pixels modified (not dense noise)           ║
    ║  • Targets: boundaries, skin/clothing transitions            ║
    ║  • Anti-natural color combinations                           ║
    ║  • Semantic traps (attention breakers)                       ║
    ║  • Phase disruption patterns                                 ║
    ║                                                               ║
    ║  "David didn't throw more rocks. He threw ONE perfect rock." ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_demo()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
