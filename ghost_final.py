"""
╔══════════════════════════════════════════════════════════════════════════════════════╗
║                    GHOST PROTOCOL: PHASE 3 - FIXED                                   ║
║                                                                                      ║
║  FIXED: Reduced phase shift magnitude to prevent image destruction                  ║
╚══════════════════════════════════════════════════════════════════════════════════════╝
"""

import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter
from PIL import Image
import gradio as gr
import tempfile
import os
import time


class GhostPhase3Engine:
    
    def __init__(self, intensity: float = 0.05):
        self.intensity = intensity

    def _apply_phase_shift(self, channel):
        """Fourier phase attack - FIXED to be subtle"""
        f_transform = np.fft.fft2(channel)
        f_shift = np.fft.fftshift(f_transform)
        
        magnitude = np.abs(f_shift)
        phase = np.angle(f_shift)
        
        # FIXED: Normalize magnitude and use MUCH smaller shift
        # Maximum phase shift: intensity * 0.1 radians (about 6 degrees)
        mag_normalized = magnitude / (magnitude.max() + 1e-10)
        phase_shift = self.intensity * 0.1 * np.sin(mag_normalized * np.pi * 2)
        
        phase += phase_shift
        
        f_modified = magnitude * np.exp(1j * phase)
        f_ishift = np.fft.ifftshift(f_modified)
        
        return np.real(np.fft.ifft2(f_ishift))

    def _apply_low_freq_poison(self, channel):
        """DCT poison - FIXED magnitude"""
        h, w = channel.shape
        f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
        
        poison_zone = max(8, int(min(h, w) * 0.08))  # Reduced to 8%
        
        # FIXED: Much smaller magnitude (was 50, now 5)
        poison = np.random.normal(0, self.intensity * 5, (poison_zone, poison_zone))
        f[1:poison_zone, 1:poison_zone] += poison  # Skip DC
        
        return idct(idct(f.T, norm='ortho').T, norm='ortho')

    def _detect_skin(self, img):
        r, g, b = img[:,:,0] * 255, img[:,:,1] * 255, img[:,:,2] * 255
        cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
        cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
        mask = ((cr >= 133) & (cr <= 180) & (cb >= 75) & (cb <= 130)).astype(np.float32)
        return gaussian_filter(mask, sigma=8)

    def attack(self, image: np.ndarray) -> tuple:
        start_time = time.time()
        h, w = image.shape[:2]
        
        if len(image.shape) == 2:
            image = np.stack([image] * 3, axis=-1)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        
        img_float = image.astype(np.float32) / 255.0
        protected = np.zeros_like(img_float)
        
        skin_mask = self._detect_skin(img_float)
        skin_amp = 1.0 + skin_mask * 1.5  # Reduced from 2.0 to 1.5 (2.5x max)
        
        for c in range(3):
            ch = img_float[:, :, c]
            ch_phase = self._apply_phase_shift(ch)
            ch_poison = self._apply_low_freq_poison(ch_phase)
            
            perturbation = ch_poison - ch
            protected[:, :, c] = ch + perturbation * skin_amp
        
        result = (np.clip(protected, 0, 1) * 255).astype(np.uint8)
        
        diff = np.abs(image.astype(float) - result.astype(float))
        mse = np.mean(diff ** 2)
        psnr = 10 * np.log10(255**2 / mse) if mse > 0 else float('inf')
        
        stats = {
            'time': time.time() - start_time,
            'psnr': psnr,
            'avg_pert': np.mean(diff),
            'skin_coverage': np.mean(skin_mask) * 100
        }
        
        return result, stats


css = """
.gradio-container { background: linear-gradient(135deg, #0f0f1a 0%, #1a1a30 100%) !important; }
"""

def process(img, intensity):
    if img is None:
        return None, None, "⏳ Esperando imagen..."
    
    engine = GhostPhase3Engine(intensity=intensity)
    protected, stats = engine.attack(img)
    
    pil = Image.fromarray(protected)
    path = os.path.join(tempfile.gettempdir(), "ghost_phase3.png")
    pil.save(path, "PNG")
    
    invisible = "✅ INVISIBLE" if stats['psnr'] >= 40 else "⚠️ Visible" if stats['psnr'] >= 35 else "❌ Muy visible"
    
    status = f"""
✅ **GHOST PHASE 3 DEPLOYED**

| Metric | Value |
|--------|-------|
| PSNR | {stats['psnr']:.1f} dB {invisible} |
| Time | {stats['time']:.2f}s |
| Skin coverage | {stats['skin_coverage']:.1f}% |
| Avg Δ | {stats['avg_pert']:.2f} |
    """
    return protected, path, status


with gr.Blocks(css=css, theme=gr.themes.Soft(primary_hue="purple")) as demo:
    
    gr.Markdown("""
    # 👻 GHOST PROTOCOL: PHASE 3 (Fixed)
    
    **Ataques:**
    - 🌀 Fourier phase shift (sutil, ~6° máx)
    - 📡 DCT low-freq poison (8% zona, sobrevive JPEG)
    - 🛡️ Skin shield 2.5x
    
    **Intensidad recomendada:** 0.3-0.6
    """)
    
    with gr.Row():
        with gr.Column():
            input_img = gr.Image(type="numpy", label="📤 Upload Image")
            intensity = gr.Slider(0.1, 1.0, value=0.4, step=0.1, label="⚡ Intensity")
            btn = gr.Button("👻 DEPLOY PHASE 3", variant="primary")
        
        with gr.Column():
            output_img = gr.Image(type="numpy", label="🔒 Protected")
            download = gr.File(label="📥 Download PNG")
            status = gr.Markdown("⏳ Waiting...")
    
    btn.click(process, [input_img, intensity], [output_img, download, status])


if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║        GHOST PROTOCOL: PHASE 3 (FIXED)                        ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║  🌀 Fourier Phase-Shift (subtle, max ~6°)                    ║
    ║  📡 Low-Frequency DCT Poison (8% zone)                       ║
    ║  🛡️ Skin Shield 2.5x                                        ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
