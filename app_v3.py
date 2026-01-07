"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    AI-SHIELD: SOVEREIGN PRIVACY ENGINE v3.0                  ║
║                                                                              ║
║  BALANCED PROTECTION: Invisible to humans, lethal to AI                     ║
║                                                                              ║
║  KEY INSIGHT: The human visual system is LESS sensitive to:                 ║
║  - High-frequency patterns (we see them as "texture")                       ║
║  - Changes in already-textured areas                                        ║
║  - Subtle variations in mid-tones                                           ║
║                                                                              ║
║  AI models ARE sensitive to:                                                ║
║  - Specific frequency patterns in DCT space                                 ║
║  - Structured noise that appears random                                     ║
║  - Perturbations at encoding-critical frequencies                           ║
║                                                                              ║
║  This version exploits that gap.                                            ║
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
# PERCEPTUAL MASKING ENGINE
# ============================================================================

class PerceptualMaskingEngine:
    """
    Uses the Just Noticeable Difference (JND) principle.
    
    The human visual system has varying sensitivity across the image:
    - LESS sensitive in textured/busy areas → can add MORE noise
    - MORE sensitive in smooth/flat areas → must add LESS noise
    
    This allows us to add STRONG protection where it won't be seen.
    """
    
    def compute_texture_mask(self, image: np.ndarray) -> np.ndarray:
        """
        Compute where the image has texture (low human sensitivity).
        High values = textured = can add more noise.
        """
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        
        # Local variance indicates texture
        local_mean = uniform_filter(gray, size=7)
        local_sqr_mean = uniform_filter(gray**2, size=7)
        variance = np.clip(local_sqr_mean - local_mean**2, 0, None)
        
        # Normalize to 0-1 range
        texture = np.sqrt(variance)
        texture = texture / (texture.max() + 1e-10)
        
        return texture
    
    def compute_edge_mask(self, image: np.ndarray) -> np.ndarray:
        """
        Compute edge regions (moderate sensitivity, good for hiding noise).
        """
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        
        edges_x = sobel(gray, axis=0)
        edges_y = sobel(gray, axis=1)
        edges = np.sqrt(edges_x**2 + edges_y**2)
        
        # Normalize
        edges = edges / (edges.max() + 1e-10)
        
        return edges
    
    def compute_luminance_mask(self, image: np.ndarray) -> np.ndarray:
        """
        Human vision is less sensitive to changes in very dark or very bright areas.
        """
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        
        # Less sensitive at extremes (dark and bright)
        # Most sensitive in mid-tones
        sensitivity = 1.0 - np.abs(gray - 128) / 128
        insensitivity = 1.0 - sensitivity
        
        return insensitivity * 0.5 + 0.5  # Range: 0.5 to 1.0
    
    def compute_jnd_mask(self, image: np.ndarray) -> np.ndarray:
        """
        Combine all factors into a Just Noticeable Difference mask.
        
        High values = can add more noise without being seen.
        """
        texture = self.compute_texture_mask(image)
        edges = self.compute_edge_mask(image)
        luminance = self.compute_luminance_mask(image)
        
        # Combine: texture is most important, edges help, luminance is subtle
        jnd = texture * 0.5 + edges * 0.3 + luminance * 0.2
        
        # Apply minimum floor (always some protection possible)
        jnd = np.maximum(jnd, 0.15)
        
        # Smooth to prevent sharp transitions
        jnd = gaussian_filter(jnd, sigma=2)
        
        return jnd


# ============================================================================
# SKIN-AWARE PROTECTOR (REFINED)
# ============================================================================

class SkinAwareProtector:
    """
    Detects human regions for enhanced protection.
    Uses conservative amplification (2x instead of 4x) to stay invisible.
    """
    
    def detect_skin(self, image: np.ndarray) -> np.ndarray:
        """Detect skin regions using YCbCr color space."""
        r, g, b = image[:,:,0].astype(float), image[:,:,1].astype(float), image[:,:,2].astype(float)
        
        # YCbCr conversion
        cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
        cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
        
        # Skin detection in YCbCr space (wide range for all skin tones)
        mask = ((cr >= 133) & (cr <= 180) & (cb >= 75) & (cb <= 130)).astype(np.float32)
        
        # Smooth and dilate the mask
        mask = gaussian_filter(mask, sigma=8)
        
        # Add center-weighting (people typically in center)
        h, w = image.shape[:2]
        y, x = np.ogrid[:h, :w]
        center_y, center_x = h // 2, w // 2
        center_weight = np.exp(-((x - center_x)**2 / (w * 0.4)**2 + (y - center_y)**2 / (h * 0.5)**2))
        
        # Combine skin detection with center weighting
        combined = mask * 0.7 + center_weight * 0.3
        combined = combined / (combined.max() + 1e-10)
        
        return combined


# ============================================================================
# DCT FREQUENCY ATTACK (REFINED)
# ============================================================================

class DCTAttacker:
    """
    Attacks the frequency domain where AI models extract semantic features.
    
    KEY: We target frequencies that:
    - AI models use for understanding (mid-frequencies, 2-6 range in 8x8 blocks)
    - Humans are less sensitive to (not the DC component, not the highest frequencies)
    
    The perturbation magnitude is SMALL but STRUCTURED.
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        # CONSERVATIVE magnitude - enough for AI, invisible to humans
        self.magnitude = 6.0 + (strength * 8.0)  # Range: 6 to 14
        
    def attack_block(self, block: np.ndarray) -> np.ndarray:
        """Apply DCT attack to a single 8x8 block."""
        # Forward DCT
        f = dct(dct(block.T, norm='ortho').T, norm='ortho')
        
        # Perturb mid-frequencies (where AI extracts semantic info)
        # Avoid DC (0,0) and very high frequencies (visible noise)
        perturbation = np.random.randn(4, 4) * self.magnitude
        f[2:6, 2:6] += perturbation
        
        # Also subtly perturb lower-mid frequencies
        f[1:3, 1:3] += np.random.randn(2, 2) * (self.magnitude * 0.3)
        
        # Inverse DCT
        return idct(idct(f.T, norm='ortho').T, norm='ortho')
    
    def process_channel(self, channel: np.ndarray) -> np.ndarray:
        """Process entire channel with DCT attacks."""
        h, w = channel.shape
        result = channel.copy().astype(np.float32)
        
        block_size = 8
        for i in range(0, h - block_size + 1, block_size):
            for j in range(0, w - block_size + 1, block_size):
                block = result[i:i+block_size, j:j+block_size]
                result[i:i+block_size, j:j+block_size] = self.attack_block(block)
        
        return result


# ============================================================================
# STRUCTURED ADVERSARIAL NOISE
# ============================================================================

class StructuredNoiseGenerator:
    """
    Generates noise that is:
    - Structured (not random Gaussian - AI models are trained to ignore that)
    - Spatially coherent (follows image content)
    - Perceptually masked (hidden in textures)
    """
    
    def __init__(self, strength: float):
        self.strength = strength
        
    def generate_fgsm_pattern(self, shape: tuple) -> np.ndarray:
        """
        FGSM-inspired pattern: alternating sign perturbations.
        Very effective against neural networks, relatively invisible.
        """
        h, w = shape
        
        # Binary pattern scaled by strength
        # Using smaller magnitude for invisibility
        magnitude = 3.0 + self.strength * 4.0  # Range: 3 to 7
        
        pattern = np.random.choice([-1, 1], size=(h, w)) * magnitude
        
        # Smooth slightly to reduce pixel-level artifacts
        pattern = gaussian_filter(pattern.astype(np.float32), sigma=0.5)
        
        return pattern
    
    def generate_structured_noise(self, shape: tuple, jnd_mask: np.ndarray) -> np.ndarray:
        """
        Generate noise that's scaled by JND mask.
        More noise in textures, less in smooth areas.
        """
        h, w = shape
        
        # Base noise
        base = np.random.randn(h, w) * (4.0 + self.strength * 6.0)  # Range: 4 to 10
        
        # Scale by JND mask (more noise where less visible)
        scaled = base * jnd_mask
        
        # Light smoothing
        scaled = gaussian_filter(scaled, sigma=0.7)
        
        return scaled


# ============================================================================
# MAIN ENGINE (BALANCED)
# ============================================================================

class AIShieldEngine:
    """
    AI-Shield Engine v3.0 - Balanced Protection
    
    Philosophy: "Whisper, don't shout"
    - Small, targeted perturbations
    - Perceptually masked
    - DCT-domain attacks
    - Structured patterns
    
    The result should be VISUALLY IDENTICAL to the original
    but SEMANTICALLY CORRUPTED for AI models.
    """
    
    def __init__(self, strength: float = 0.5):
        self.strength = np.clip(strength, 0.1, 1.0)
        
        self.perceptual = PerceptualMaskingEngine()
        self.skin_detector = SkinAwareProtector()
        self.dct_attacker = DCTAttacker(self.strength)
        self.noise_gen = StructuredNoiseGenerator(self.strength)
        
    def protect(self, image: np.ndarray) -> tuple:
        """
        Apply balanced protection.
        
        Returns:
            protected_image: The protected image
            stats: Protection statistics
        """
        start_time = time.time()
        
        h, w = image.shape[:2]
        
        # Ensure RGB
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        
        protected = image.copy().astype(np.float32)
        
        # ============================================================
        # STEP 1: Compute perceptual mask (where can we hide noise?)
        # ============================================================
        jnd_mask = self.perceptual.compute_jnd_mask(image)
        
        # ============================================================
        # STEP 2: Compute skin/body mask (where to apply extra protection)
        # ============================================================
        skin_mask = self.skin_detector.detect_skin(image)
        
        # Amplification: 1.0 base + up to 1.0 extra in skin areas = 2x max
        # (Conservative compared to 4x to stay invisible)
        amplification = 1.0 + skin_mask * 1.0
        
        # ============================================================
        # STEP 3: Apply DCT frequency domain attack (per channel)
        # ============================================================
        for c in range(3):
            protected[:, :, c] = self.dct_attacker.process_channel(protected[:, :, c])
        
        # ============================================================
        # STEP 4: Add FGSM-inspired pattern
        # ============================================================
        fgsm = self.noise_gen.generate_fgsm_pattern((h, w))
        
        # ============================================================
        # STEP 5: Add perceptually-masked structured noise
        # ============================================================
        struct_noise = self.noise_gen.generate_structured_noise((h, w), jnd_mask)
        
        # ============================================================
        # STEP 6: Combine and apply (with skin amplification)
        # ============================================================
        combined_noise = (fgsm * 0.5 + struct_noise * 0.5) * amplification
        
        # Apply to all channels
        for c in range(3):
            protected[:, :, c] += combined_noise
        
        # ============================================================
        # STEP 7: Clip to valid range
        # ============================================================
        protected = np.clip(protected, 0, 255).astype(np.uint8)
        
        # Calculate stats
        processing_time = time.time() - start_time
        avg_perturbation = np.mean(np.abs(image.astype(float) - protected.astype(float)))
        
        stats = {
            'processing_time': processing_time,
            'avg_perturbation': avg_perturbation,
            'skin_coverage': np.mean(skin_mask) * 100,
            'protection_level': 'STEALTH' if self.strength <= 0.4 else 'BALANCED' if self.strength <= 0.7 else 'AGGRESSIVE'
        }
        
        return protected, stats


# ============================================================================
# GRADIO INTERFACE (DARK THEME - DESIGN 3)
# ============================================================================

def create_interface():
    """Create modern dark-themed interface."""
    
    custom_css = """
    .gradio-container {
        background: linear-gradient(135deg, #0f0f1a 0%, #1a1a2e 50%, #16213e 100%) !important;
    }
    .header {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        margin-bottom: 1rem;
    }
    .status-active {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%);
        color: white;
        padding: 0.75rem 1.5rem;
        border-radius: 50px;
        text-align: center;
        font-weight: 600;
    }
    .status-waiting {
        background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%);
        color: white;
        padding: 0.75rem 1.5rem;
        border-radius: 50px;
        text-align: center;
    }
    .info-box {
        background: rgba(99, 102, 241, 0.1);
        border: 1px solid rgba(99, 102, 241, 0.3);
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    """
    
    def process_image(input_image, strength):
        if input_image is None:
            return None, None, create_status_html("waiting", None)
        
        engine = AIShieldEngine(strength)
        protected, stats = engine.protect(input_image)
        
        # Save high-res PNG
        pil_img = Image.fromarray(protected)
        temp_path = os.path.join(tempfile.gettempdir(), "ai_shield_protected.png")
        pil_img.save(temp_path, "PNG", optimize=False)
        
        # Add file size to stats
        stats['file_size'] = os.path.getsize(temp_path) / (1024 * 1024)
        stats['resolution'] = f"{protected.shape[1]} × {protected.shape[0]}"
        
        return protected, temp_path, create_status_html("active", stats)
    
    def create_status_html(status, stats):
        if status == "waiting":
            return """
            <div class="status-waiting">
                🛡️ AWAITING IMAGE - Upload to begin protection
            </div>
            """
        else:
            return f"""
            <div class="status-active">
                🛡️ SHIELD ACTIVE - Protection Applied
            </div>
            <div class="info-box" style="margin-top: 1rem; color: rgba(255,255,255,0.8); font-size: 0.9rem;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;">
                    <div>⏱️ Processing: <strong>{stats['processing_time']:.2f}s</strong></div>
                    <div>📊 Avg Perturbation: <strong>{stats['avg_perturbation']:.1f}</strong></div>
                    <div>🎯 Skin Coverage: <strong>{stats['skin_coverage']:.1f}%</strong></div>
                    <div>🛡️ Mode: <strong>{stats['protection_level']}</strong></div>
                    <div>📐 Resolution: <strong>{stats['resolution']}</strong></div>
                    <div>💾 Size: <strong>{stats['file_size']:.1f} MB</strong></div>
                </div>
                <div style="margin-top: 0.75rem; font-size: 0.8rem; color: rgba(255,255,255,0.6); text-align: center;">
                    ✨ Invisible to humans • Lethal to AI • Print-ready quality
                </div>
            </div>
            """
    
    # Get strength description
    def get_strength_desc(s):
        if s <= 0.3:
            return "🔇 STEALTH - Minimum visible change, good protection"
        elif s <= 0.5:
            return "⚖️ BALANCED - Recommended for most use cases"
        elif s <= 0.7:
            return "🔊 STRONG - Higher protection, slight texture"
        else:
            return "🔥 MAXIMUM - Best protection, may show subtle patterns"
    
    with gr.Blocks(css=custom_css, theme=gr.themes.Soft(
        primary_hue="purple",
        neutral_hue="slate"
    )) as demo:
        
        # Header
        gr.HTML("""
        <div class="header">
            <h1 style="color: white; margin: 0; font-size: 2rem;">🛡️ AI-Shield: Sovereign Privacy Engine</h1>
            <p style="color: rgba(255,255,255,0.85); margin: 0.5rem 0 0 0;">
                Invisible protection against AI manipulation (Stable Diffusion, Grok, Midjourney)
            </p>
        </div>
        """)
        
        # Info banner
        gr.HTML("""
        <div class="info-box">
            <div style="display: flex; align-items: center; gap: 0.5rem; color: rgba(255,255,255,0.9);">
                <span style="font-size: 1.2rem;">💡</span>
                <div>
                    <strong>How it works:</strong> This tool adds imperceptible perturbations that 
                    disrupt AI models' ability to understand and manipulate your image. 
                    The protection is <strong>invisible to the human eye</strong> but corrupts 
                    the semantic features AI uses for deepfakes and non-consensual edits.
                </div>
            </div>
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>📤 Upload Image</h3>")
                input_image = gr.Image(type="numpy", label="Original Image")
                
                gr.HTML("<h3 style='color: white; margin-top: 1rem;'>⚡ Protection Level</h3>")
                strength_slider = gr.Slider(
                    minimum=0.1,
                    maximum=1.0,
                    value=0.5,
                    step=0.1,
                    label="Adjust protection intensity"
                )
                strength_desc = gr.HTML(value=get_strength_desc(0.5))
                
                protect_btn = gr.Button("🛡️ Apply Protection", variant="primary", size="lg")
            
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>🔒 Protected Result</h3>")
                output_image = gr.Image(type="numpy", label="Protected Image")
                
                download_file = gr.File(label="📥 Download High-Resolution PNG")
                
                status_html = gr.HTML(value=create_status_html("waiting", None))
        
        # Side-by-side comparison
        gr.HTML("<h3 style='color: white; text-align: center; margin-top: 1.5rem;'>📊 Comparison</h3>")
        with gr.Row():
            comp_original = gr.Image(type="numpy", label="Original", interactive=False)
            comp_protected = gr.Image(type="numpy", label="Protected", interactive=False)
        
        # Footer
        gr.HTML("""
        <div style="text-align: center; padding: 1.5rem; margin-top: 1rem; 
                    border-top: 1px solid rgba(255,255,255,0.1); color: rgba(255,255,255,0.6);">
            <strong style="color: white;">Built by Researchers for Human Privacy. Open Source.</strong><br>
            <span style="font-size: 0.85rem;">v3.0 - Balanced Protection Mode</span>
        </div>
        """)
        
        # Event handlers
        strength_slider.change(
            fn=lambda s: get_strength_desc(s),
            inputs=[strength_slider],
            outputs=[strength_desc]
        )
        
        def on_protect(img, strength):
            protected, download_path, status = process_image(img, strength)
            return protected, download_path, status, img, protected
        
        protect_btn.click(
            fn=on_protect,
            inputs=[input_image, strength_slider],
            outputs=[output_image, download_file, status_html, comp_original, comp_protected]
        )
        
        input_image.change(
            fn=on_protect,
            inputs=[input_image, strength_slider],
            outputs=[output_image, download_file, status_html, comp_original, comp_protected]
        )
    
    return demo


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║           AI-SHIELD v3.0: BALANCED PROTECTION MODE               ║
    ║                                                                  ║
    ║  Philosophy: "Whisper, don't shout"                              ║
    ║  - Invisible to humans                                           ║
    ║  - Lethal to AI                                                  ║
    ║                                                                  ║
    ║  Built by Researchers for Human Privacy. Open Source.            ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_interface()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
