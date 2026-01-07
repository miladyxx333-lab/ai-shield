"""
╔══════════════════════════════════════════════════════════════════════════════╗
║           AI-SHIELD v4.0: MULTI-VECTOR HYBRID ATTACK                         ║
║                                                                              ║
║  REALITY CHECK:                                                              ║
║  Modern diffusion models are TRAINED to be robust against simple noise.     ║
║  This version uses MULTIPLE attack vectors simultaneously, making it        ║
║  harder for models to defend against all of them at once.                   ║
║                                                                              ║
║  ATTACK VECTORS:                                                             ║
║  1. DCT Frequency Poisoning (randomized, not patterned)                     ║
║  2. Adversarial Texture Injection                                           ║
║  3. Semantic Boundary Corruption                                            ║
║  4. Multi-scale Latent Disruption                                           ║
║  5. Color Space Perturbation                                                ║
║                                                                              ║
║  VISIBILITY CONTROL: Uses adaptive masking to hide perturbations            ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter, sobel, uniform_filter
from PIL import Image
import gradio as gr
import tempfile
import os
import time

# ============================================================================
# ADVANCED PROTECTION ENGINE
# ============================================================================

class AdaptiveMask:
    """Computes where noise can be hidden without being visible."""
    
    @staticmethod
    def compute(image: np.ndarray) -> np.ndarray:
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        
        # Texture detection (local variance)
        local_mean = uniform_filter(gray, size=5)
        local_sqr = uniform_filter(gray**2, size=5)
        variance = np.sqrt(np.clip(local_sqr - local_mean**2, 0, None))
        texture = variance / (variance.max() + 1e-10)
        
        # Edge detection
        edges = np.sqrt(sobel(gray, 0)**2 + sobel(gray, 1)**2)
        edges = edges / (edges.max() + 1e-10)
        
        # Combine: more noise allowed in textures and edges
        mask = texture * 0.6 + edges * 0.4
        mask = np.clip(mask, 0.2, 1.0)  # Minimum 20% everywhere
        
        return gaussian_filter(mask, sigma=2)


class DCTPoisoner:
    """
    Injects RANDOMIZED poison into DCT frequencies.
    Unlike regular patterns, randomized poison is harder to filter out.
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        # Magnitude scales with strength
        self.base_mag = 8.0 + strength * 20.0  # 8 to 28
        
    def poison_channel(self, channel: np.ndarray) -> np.ndarray:
        """Apply DCT poisoning to entire channel."""
        h, w = channel.shape
        
        # Full-image DCT
        f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
        
        # Create RANDOMIZED poison (not patterned like ghost_shield)
        # Random is harder to predict and filter
        poison = np.random.randn(h, w) * self.base_mag
        
        # Apply with frequency-dependent weighting
        # More poison in mid-frequencies (AI-sensitive, human-insensitive)
        freq_weight = np.zeros((h, w))
        
        # Create frequency importance map
        for i in range(h):
            for j in range(w):
                # Normalize positions
                fi = i / h
                fj = j / w
                # Mid-frequencies get highest weight
                weight = np.exp(-((fi - 0.25)**2 + (fj - 0.25)**2) / 0.1)
                freq_weight[i, j] = weight
        
        # Apply weighted poison
        f += poison * freq_weight * self.strength
        
        # Also inject some structured interference (helps against inpainting)
        x = np.arange(w)
        y = np.arange(h)
        xx, yy = np.meshgrid(x, y)
        interference = np.sin(xx * 0.1 * self.strength + yy * 0.15 * self.strength)
        
        # Add interference to specific frequency bands
        f[h//8:h//2, w//8:w//2] += interference[h//8:h//2, w//8:w//2] * self.base_mag * 0.5
        
        # Inverse DCT
        return idct(idct(f.T, norm='ortho').T, norm='ortho')


class TextureCorruptor:
    """
    Injects adversarial texture patterns that disrupt skin/clothing generation.
    These patterns mimic real textures but are semantically corrupted.
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        
    def generate(self, shape: tuple, skin_mask: np.ndarray) -> np.ndarray:
        h, w = shape
        
        # Multi-frequency texture corruption
        texture = np.zeros((h, w), dtype=np.float32)
        
        # Layer 1: Fine fabric-like pattern (disrupts clothing generation)
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        fabric = np.sin(x * 0.3) * np.cos(y * 0.35) * 4
        fabric += np.sin(x * 0.7 + y * 0.5) * 3
        texture += fabric * self.strength
        
        # Layer 2: Skin-like micro-texture (disrupts skin generation)
        skin_texture = np.random.randn(h, w)
        skin_texture = gaussian_filter(skin_texture, sigma=1.5) * 5
        texture += skin_texture * skin_mask * self.strength
        
        # Layer 3: Random high-frequency detail
        hf_noise = np.random.randn(h, w)
        hf_noise = gaussian_filter(hf_noise, sigma=0.5) * 3
        texture += hf_noise * self.strength
        
        return texture


class SemanticCorruptor:
    """
    Disrupts the semantic boundaries that AI uses to understand body parts.
    Specifically targets clothing/skin boundaries.
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        
    def find_boundaries(self, image: np.ndarray, skin_mask: np.ndarray) -> np.ndarray:
        """Find clothing/skin boundaries."""
        # Gradient of skin mask = boundaries
        grad_x = sobel(skin_mask, axis=1)
        grad_y = sobel(skin_mask, axis=0)
        boundaries = np.sqrt(grad_x**2 + grad_y**2)
        boundaries = boundaries / (boundaries.max() + 1e-10)
        
        # Also consider color edges
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        color_edges = np.sqrt(sobel(gray, 0)**2 + sobel(gray, 1)**2)
        color_edges = color_edges / (color_edges.max() + 1e-10)
        
        combined = boundaries * 0.6 + color_edges * 0.4
        return gaussian_filter(combined, sigma=3)
    
    def corrupt(self, shape: tuple, boundaries: np.ndarray) -> np.ndarray:
        h, w = shape
        
        # Create confusion pattern at boundaries
        noise = np.random.randn(h, w)
        noise = gaussian_filter(noise, sigma=2) * 15 * self.strength
        
        # Apply stronger at boundaries
        corruption = noise * (1.0 + boundaries * 2.0)
        
        return corruption


class SkinDetector:
    """Detects human skin/body regions."""
    
    @staticmethod
    def detect(image: np.ndarray) -> np.ndarray:
        r, g, b = image[:,:,0].astype(float), image[:,:,1].astype(float), image[:,:,2].astype(float)
        
        # YCbCr skin detection
        cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
        cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
        
        # Wide range for all skin tones
        mask = ((cr >= 130) & (cr <= 185) & (cb >= 70) & (cb <= 135)).astype(np.float32)
        mask = gaussian_filter(mask, sigma=10)
        
        # Center weighting (subjects usually centered)
        h, w = image.shape[:2]
        y, x = np.ogrid[:h, :w]
        center = np.exp(-((x - w/2)**2 / (w*0.4)**2 + (y - h/2)**2 / (h*0.5)**2))
        
        combined = mask * 0.7 + center * 0.3
        return combined / (combined.max() + 1e-10)


class ColorSpaceAttack:
    """
    Attacks in multiple color spaces simultaneously.
    Some models are more sensitive in certain color spaces.
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        
    def attack(self, image: np.ndarray) -> np.ndarray:
        h, w = image.shape[:2]
        result = image.copy().astype(np.float32)
        
        # Attack 1: RGB channel decorrelation
        for c in range(3):
            offset = (c - 1) * 2 * self.strength
            result[:,:,c] += np.random.randn(h, w) * (3 + self.strength * 5) + offset
        
        # Attack 2: Hue shift in colored regions
        # Convert to HSV-like space
        r, g, b = result[:,:,0], result[:,:,1], result[:,:,2]
        max_rgb = np.maximum(np.maximum(r, g), b)
        min_rgb = np.minimum(np.minimum(r, g), b)
        saturation = (max_rgb - min_rgb) / (max_rgb + 1e-10)
        
        # Perturb more in saturated (colored) regions
        color_mask = saturation
        perturbation = np.random.randn(h, w) * self.strength * 8 * color_mask
        
        result[:,:,0] += perturbation
        result[:,:,1] += perturbation * 0.8
        result[:,:,2] += perturbation * 0.6
        
        return result


class AIShieldV4:
    """
    Multi-Vector Hybrid Attack System
    
    Combines ALL attack vectors simultaneously, making it much harder
    for AI models to defend against all of them at once.
    """
    
    def __init__(self, strength: float = 0.5):
        # Enhanced strength range
        self.strength = np.clip(strength, 0.3, 1.0)
        
        # Initialize all attack modules
        self.dct_poisoner = DCTPoisoner(self.strength)
        self.texture_corruptor = TextureCorruptor(self.strength)
        self.semantic_corruptor = SemanticCorruptor(self.strength)
        self.color_attacker = ColorSpaceAttack(self.strength)
        
    def protect(self, image: np.ndarray) -> tuple:
        start_time = time.time()
        
        h, w = image.shape[:2]
        
        # Ensure RGB
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        
        # ========================================
        # STEP 1: Compute adaptive visibility mask
        # ========================================
        visibility_mask = AdaptiveMask.compute(image)
        
        # ========================================
        # STEP 2: Detect skin/body regions
        # ========================================
        skin_mask = SkinDetector.detect(image)
        
        # ========================================
        # STEP 3: Find semantic boundaries
        # ========================================
        boundaries = self.semantic_corruptor.find_boundaries(image, skin_mask)
        
        # ========================================
        # STEP 4: Apply DCT poisoning (per channel)
        # ========================================
        poisoned = np.zeros_like(image, dtype=np.float32)
        for c in range(3):
            poisoned[:,:,c] = self.dct_poisoner.poison_channel(image[:,:,c].astype(np.float32))
        
        # ========================================
        # STEP 5: Apply color space attack
        # ========================================
        poisoned = self.color_attacker.attack(poisoned)
        
        # ========================================
        # STEP 6: Add texture corruption
        # ========================================
        texture_noise = self.texture_corruptor.generate((h, w), skin_mask)
        
        # ========================================
        # STEP 7: Add semantic boundary corruption
        # ========================================
        boundary_noise = self.semantic_corruptor.corrupt((h, w), boundaries)
        
        # ========================================
        # STEP 8: Combine all noise layers
        # ========================================
        total_noise = texture_noise + boundary_noise
        
        # Apply with skin amplification (2.5x in skin regions)
        amplification = 1.0 + skin_mask * 1.5
        
        # Apply with visibility masking
        masked_noise = total_noise * amplification * visibility_mask
        
        # Add to poisoned image
        for c in range(3):
            poisoned[:,:,c] += masked_noise
        
        # ========================================
        # STEP 9: Final clipping
        # ========================================
        protected = np.clip(poisoned, 0, 255).astype(np.uint8)
        
        # Calculate stats
        processing_time = time.time() - start_time
        avg_change = np.mean(np.abs(image.astype(float) - protected.astype(float)))
        
        stats = {
            'processing_time': processing_time,
            'avg_perturbation': avg_change,
            'skin_coverage': np.mean(skin_mask) * 100,
            'boundary_coverage': np.mean(boundaries > 0.3) * 100,
            'protection_level': 'AGGRESSIVE' if self.strength > 0.6 else 'BALANCED'
        }
        
        return protected, stats


# ============================================================================
# GRADIO INTERFACE
# ============================================================================

def create_interface():
    custom_css = """
    .gradio-container { background: linear-gradient(135deg, #0a0a15 0%, #1a1a30 100%) !important; }
    .header { background: linear-gradient(90deg, #dc2626 0%, #991b1b 100%); padding: 1.5rem; 
              border-radius: 12px; text-align: center; margin-bottom: 1rem; }
    .warning { background: rgba(220, 38, 38, 0.15); border: 1px solid rgba(220, 38, 38, 0.4);
               border-radius: 10px; padding: 1rem; margin: 0.5rem 0; }
    .status { background: linear-gradient(135deg, #10b981 0%, #059669 100%); color: white;
              padding: 1rem; border-radius: 10px; text-align: center; }
    """
    
    def process_image(input_image, strength):
        if input_image is None:
            return None, None, "<div class='status' style='background: #6366f1;'>⏳ Waiting for image...</div>"
        
        engine = AIShieldV4(strength)
        protected, stats = engine.protect(input_image)
        
        # Save high-res
        pil_img = Image.fromarray(protected)
        temp_path = os.path.join(tempfile.gettempdir(), "ai_shield_v4_protected.png")
        pil_img.save(temp_path, "PNG", optimize=False)
        
        stats['file_size'] = os.path.getsize(temp_path) / (1024 * 1024)
        stats['resolution'] = f"{protected.shape[1]} × {protected.shape[0]}"
        
        status_html = f"""
        <div class='status'>
            🛡️ PROTECTION APPLIED - Multi-Vector Attack Active
        </div>
        <div style="margin-top: 1rem; background: rgba(255,255,255,0.05); padding: 1rem; 
                    border-radius: 10px; color: rgba(255,255,255,0.8); font-size: 0.9rem;">
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;">
                <div>⏱️ Time: <b>{stats['processing_time']:.2f}s</b></div>
                <div>📊 Perturbation: <b>{stats['avg_perturbation']:.1f}</b></div>
                <div>🎯 Skin: <b>{stats['skin_coverage']:.1f}%</b></div>
                <div>🔗 Boundaries: <b>{stats['boundary_coverage']:.1f}%</b></div>
                <div>📐 Res: <b>{stats['resolution']}</b></div>
                <div>💾 Size: <b>{stats['file_size']:.1f} MB</b></div>
            </div>
        </div>
        """
        
        return protected, temp_path, status_html
    
    with gr.Blocks(css=custom_css, theme=gr.themes.Soft(primary_hue="red", neutral_hue="slate")) as demo:
        
        gr.HTML("""
        <div class="header">
            <h1 style="color: white; margin: 0; font-size: 2rem;">⚔️ AI-Shield v4.0: Multi-Vector Attack</h1>
            <p style="color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0;">
                Aggressive protection against AI manipulation
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div class="warning">
            <div style="color: rgba(255,255,255,0.9);">
                <strong>⚠️ Honest Disclosure:</strong> Modern AI models are trained to be robust against 
                adversarial perturbations. While this tool uses multiple attack vectors simultaneously, 
                <strong>no defense is 100% effective</strong> against well-funded AI systems. 
                This is an active area of research with no guaranteed solutions.
            </div>
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>📤 Upload Image</h3>")
                input_image = gr.Image(type="numpy", label="Original")
                
                strength_slider = gr.Slider(0.3, 1.0, value=0.7, step=0.1, 
                                           label="⚡ Attack Intensity (higher = more visible but stronger)")
                
                protect_btn = gr.Button("⚔️ APPLY MULTI-VECTOR ATTACK", variant="primary", size="lg")
            
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>🔒 Protected Result</h3>")
                output_image = gr.Image(type="numpy", label="Protected")
                download_file = gr.File(label="📥 Download PNG")
                status = gr.HTML(value="<div class='status' style='background: #6366f1;'>⏳ Waiting...</div>")
        
        gr.HTML("""
        <div style="text-align: center; padding: 1rem; color: rgba(255,255,255,0.6); margin-top: 1rem;">
            <strong>v4.0</strong> - DCT Poisoning • Texture Corruption • Semantic Boundary Attack • 
            Color Space Perturbation • Adaptive Masking
        </div>
        """)
        
        protect_btn.click(
            fn=process_image,
            inputs=[input_image, strength_slider],
            outputs=[output_image, download_file, status]
        )
        
        input_image.change(
            fn=process_image,
            inputs=[input_image, strength_slider],
            outputs=[output_image, download_file, status]
        )
    
    return demo


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║              AI-SHIELD v4.0: MULTI-VECTOR ATTACK                 ║
    ╠══════════════════════════════════════════════════════════════════╣
    ║  Attack Vectors:                                                 ║
    ║  • DCT Frequency Poisoning (randomized)                         ║
    ║  • Adversarial Texture Injection                                ║
    ║  • Semantic Boundary Corruption                                 ║
    ║  • Color Space Perturbation                                     ║
    ║  • Adaptive Visibility Masking                                  ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_interface()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
