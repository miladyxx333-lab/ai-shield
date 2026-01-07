"""
╔══════════════════════════════════════════════════════════════════════════════════════╗
║                    GHOST PROTOCOL: PHASE 3 IMPLEMENTATION                            ║
║                                                                                      ║
║  Sovereign Privacy Engine                                                            ║
║  Focus: Phase-Shift Disruption & Low-Frequency Poisoning                            ║
║                                                                                      ║
║  ATTACK VECTORS:                                                                     ║
║  ├── Phase-Shift Disruption (Fourier domain - geometry attack)                      ║
║  └── Low-Frequency DCT Poisoning (survives JPEG compression)                        ║
║                                                                                      ║
║  Invisible to humans. Catastrophic for AI.                                          ║
╚══════════════════════════════════════════════════════════════════════════════════════╝
"""

import numpy as np
import cv2
from scipy.fftpack import dct, idct
from PIL import Image
import gradio as gr
import tempfile
import os
import time


class GhostProtocolEngine:
    """
    Sovereign Privacy Engine - Phase 3
    Focus: Phase-Shift Disruption & Low-Frequency Poisoning
    """
    
    def __init__(self, intensity: float = 0.05):
        self.intensity = intensity

    def _apply_phase_shift(self, channel: np.ndarray) -> np.ndarray:
        """
        Fourier Transform attack on the phase domain.
        
        WHY THIS WORKS:
        - Magnitude encodes WHAT (textures, intensities)
        - Phase encodes WHERE (structure, positions)
        - AI relies on phase coherence for understanding
        - Shifting phase = invisible to humans, catastrophic for AI
        """
        # Fourier Transform
        f_transform = np.fft.fft2(channel)
        f_shift = np.fft.fftshift(f_transform)
        
        # Generate mathematical 'ghost' in phase domain
        magnitude = np.abs(f_shift)
        phase = np.angle(f_shift)
        
        # Phase shift: invisible to humans, catastrophic for AI
        # The shift is data-dependent (based on magnitude) - makes it harder to reverse
        phase += self.intensity * np.sin(magnitude * 0.1)
        
        # Reconstruction
        f_modified = magnitude * np.exp(1j * phase)
        f_ishift = np.fft.ifftshift(f_modified)
        
        return np.real(np.fft.ifft2(f_ishift))

    def _apply_low_freq_poison(self, channel: np.ndarray) -> np.ndarray:
        """
        DCT attack on low frequencies (survives JPEG compression).
        
        WHY LOW FREQUENCIES:
        - JPEG preserves low frequencies (they're "important")
        - High-frequency noise gets filtered
        - Low-frequency poison becomes STRUCTURAL
        - Can't remove without destroying the image itself
        """
        h, w = channel.shape
        
        # Full-image DCT
        f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
        
        # Inject 'poison' in the first coefficients (structural zone)
        poison_zone = max(8, int(min(h, w) * 0.1))  # Top 10% of frequencies
        
        # Gaussian poison - structured but unpredictable
        poison = np.random.normal(0, self.intensity * 50, (poison_zone, poison_zone))
        f[:poison_zone, :poison_zone] += poison
        
        # Inverse DCT
        return idct(idct(f.T, norm='ortho').T, norm='ortho')

    def _detect_skin(self, img: np.ndarray) -> np.ndarray:
        """
        Detect skin regions using YCbCr color space.
        Returns mask (0-1) where 1 = skin.
        """
        # Assuming input is float [0, 1]
        r, g, b = img[:,:,0] * 255, img[:,:,1] * 255, img[:,:,2] * 255
        
        # YCbCr conversion
        cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
        cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
        
        # Skin detection
        mask = ((cr >= 133) & (cr <= 180) & (cb >= 75) & (cb <= 130)).astype(np.float32)
        
        # Smooth and expand
        from scipy.ndimage import gaussian_filter
        mask = gaussian_filter(mask, sigma=8)
        
        return mask

    def protect(self, image: np.ndarray) -> tuple:
        """
        Apply Phase 3 Ghost Protocol protection.
        
        Returns:
            protected: Protected image (numpy array)
            stats: Protection statistics
        """
        start_time = time.time()
        
        h, w = image.shape[:2]
        
        # Normalize to [0, 1]
        img_float = image.astype(np.float32) / 255.0
        protected = np.zeros_like(img_float)
        
        # Detect skin for 3x amplification
        skin_mask = self._detect_skin(img_float)
        skin_amplification = 1.0 + skin_mask * 2.0  # 3x in skin regions
        
        for c in range(3):
            channel = img_float[:, :, c]
            
            # Layer 1: Phase-Shift Disruption (Geometry Attack)
            ch_phase = self._apply_phase_shift(channel)
            
            # Layer 2: Low-Frequency DCT Poison (Structural Attack)
            ch_poison = self._apply_low_freq_poison(ch_phase)
            
            # Apply skin amplification
            perturbation = ch_poison - channel
            amplified_perturbation = perturbation * skin_amplification
            
            protected[:, :, c] = channel + amplified_perturbation
        
        # Clip and convert back to uint8
        result = (np.clip(protected, 0, 1) * 255).astype(np.uint8)
        
        # Calculate stats
        processing_time = time.time() - start_time
        diff = np.abs(image.astype(float) - result.astype(float))
        
        # Calculate PSNR
        mse = np.mean(diff ** 2)
        psnr = 10 * np.log10(255**2 / mse) if mse > 0 else float('inf')
        
        stats = {
            'time': processing_time,
            'psnr': psnr,
            'avg_perturbation': np.mean(diff),
            'max_perturbation': np.max(diff),
            'skin_coverage': np.mean(skin_mask) * 100,
            'invisible': psnr >= 40
        }
        
        return result, stats


# ============================================================================
# GRADIO INTERFACE (Dark Theme Design 3)
# ============================================================================

def create_interface():
    css = """
    .gradio-container {
        background: linear-gradient(135deg, #0a0a12 0%, #12121f 40%, #0d1a2d 100%) !important;
        font-family: 'Inter', 'Segoe UI', sans-serif !important;
    }
    .header {
        background: linear-gradient(90deg, #8b5cf6 0%, #7c3aed 50%, #6d28d9 100%);
        padding: 2rem;
        border-radius: 16px;
        text-align: center;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 40px rgba(139, 92, 246, 0.3);
    }
    .info-box {
        background: rgba(139, 92, 246, 0.1);
        border: 1px solid rgba(139, 92, 246, 0.3);
        border-radius: 12px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .status-success {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.15), rgba(5, 150, 105, 0.15));
        border: 1px solid rgba(16, 185, 129, 0.4);
    }
    """
    
    engine_cache = {}
    
    def process(img, intensity):
        if img is None:
            return None, None, create_status("waiting")
        
        # Create/reuse engine
        if intensity not in engine_cache:
            engine_cache[intensity] = GhostProtocolEngine(intensity=intensity)
        engine = engine_cache[intensity]
        
        protected, stats = engine.protect(img)
        
        # Save PNG
        pil = Image.fromarray(protected)
        path = os.path.join(tempfile.gettempdir(), "ghost_phase3_protected.png")
        pil.save(path, "PNG", compress_level=0)
        stats['file_size'] = os.path.getsize(path) / (1024 * 1024)
        
        return protected, path, create_status("complete", stats)
    
    def create_status(state, stats=None):
        if state == "waiting":
            return """
            <div class="info-box" style="text-align: center; color: rgba(255,255,255,0.6);">
                👻 GHOST PROTOCOL PHASE 3: Awaiting image...
            </div>
            """
        
        psnr_ok = stats['psnr'] >= 40
        return f"""
        <div class="info-box status-success">
            <div style="text-align: center; font-size: 1.2rem; font-weight: 600; color: #10b981; margin-bottom: 0.75rem;">
                👻 PHASE 3 DEPLOYED
            </div>
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem; color: rgba(255,255,255,0.9); font-size: 0.9rem;">
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">PSNR</div>
                    <div style="font-weight: 600;">{'✓' if psnr_ok else '⚠'} {stats['psnr']:.1f} dB</div>
                </div>
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Invisible</div>
                    <div style="font-weight: 600;">{'✓ Yes' if stats['invisible'] else '⚠ Visible'}</div>
                </div>
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Skin Boost</div>
                    <div style="font-weight: 600;">{stats['skin_coverage']:.1f}%</div>
                </div>
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Time</div>
                    <div style="font-weight: 600;">{stats['time']:.2f}s</div>
                </div>
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Avg Δ</div>
                    <div style="font-weight: 600;">{stats['avg_perturbation']:.2f}</div>
                </div>
                <div>
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Size</div>
                    <div style="font-weight: 600;">{stats['file_size']:.2f} MB</div>
                </div>
            </div>
        </div>
        """
    
    with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="violet", neutral_hue="slate")) as demo:
        
        gr.HTML("""
        <div class="header">
            <h1 style="color: white; margin: 0; font-size: 2.2rem; font-weight: 700;">
                👻 GHOST PROTOCOL: PHASE 3
            </h1>
            <p style="color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0;">
                Phase-Shift Disruption & Low-Frequency Poisoning
            </p>
        </div>
        """)
        
        gr.HTML("""
        <div class="info-box">
            <div style="color: rgba(255,255,255,0.9);">
                <div style="font-weight: 600; color: #8b5cf6; margin-bottom: 0.5rem;">Attack Vectors:</div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; font-size: 0.9rem;">
                    <div>
                        <b>🌀 Phase-Shift (Fourier)</b><br>
                        <span style="font-size: 0.8rem; color: rgba(255,255,255,0.6);">
                            Shifts phase using: φ += intensity × sin(|F| × 0.1)
                        </span>
                    </div>
                    <div>
                        <b>📡 Low-Freq DCT Poison</b><br>
                        <span style="font-size: 0.8rem; color: rgba(255,255,255,0.6);">
                            Injects noise in top 10% of DCT coefficients
                        </span>
                    </div>
                </div>
                <div style="margin-top: 0.75rem; font-size: 0.85rem; color: rgba(255,255,255,0.7);">
                    <b>+ Skin Shield:</b> 3x amplification on detected human regions
                </div>
            </div>
        </div>
        """)
        
        with gr.Row():
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>📤 Original Image</h3>")
                input_img = gr.Image(type="numpy", label="Upload your image")
                
                intensity = gr.Slider(0.02, 0.12, value=0.05, step=0.01,
                    label="⚡ Intensity",
                    info="0.04-0.06 = invisible but effective")
                
                btn = gr.Button("👻 DEPLOY PHASE 3", variant="primary", size="lg")
            
            with gr.Column():
                gr.HTML("<h3 style='color: white;'>🔒 Protected Image</h3>")
                output_img = gr.Image(type="numpy", label="Ghost-protected")
                download = gr.File(label="📥 Download PNG")
                status = gr.HTML(value=create_status("waiting"))
        
        gr.HTML("""
        <div style="text-align: center; padding: 1rem; color: rgba(255,255,255,0.4); font-size: 0.85rem;">
            Ghost Protocol Phase 3 | Fourier Phase Attack + DCT Low-Freq Poison | Zero-API
        </div>
        """)
        
        btn.click(process, [input_img, intensity], [output_img, download, status])
        input_img.change(process, [input_img, intensity], [output_img, download, status])
    
    return demo


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║              GHOST PROTOCOL: PHASE 3                          ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  Attack Vectors:                                              ║
    ║  🌀 Phase-Shift Disruption (Fourier domain)                  ║
    ║  📡 Low-Frequency DCT Poisoning (compression-resistant)      ║
    ║  🛡️ Skin Shield: 3x amplification on silhouettes            ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_interface()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
