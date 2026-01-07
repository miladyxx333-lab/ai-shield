"""GHOST PROTOCOL PHASE 3 - MINIMAL VERSION"""

import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter
from PIL import Image
import gradio as gr
import tempfile
import os

def apply_ghost_protocol(image, intensity):
    """Apply Phase 3 protection"""
    if image is None:
        return None
    
    h, w = image.shape[:2]
    img_float = image.astype(np.float32) / 255.0
    protected = np.zeros_like(img_float)
    
    for c in range(3):
        ch = img_float[:, :, c]
        
        # Phase shift (Fourier)
        f = np.fft.fft2(ch)
        f_shift = np.fft.fftshift(f)
        mag = np.abs(f_shift)
        phase = np.angle(f_shift)
        
        mag_norm = mag / (mag.max() + 1e-10)
        phase += intensity * 0.1 * np.sin(mag_norm * np.pi * 2)
        
        f_mod = mag * np.exp(1j * phase)
        ch = np.real(np.fft.ifft2(np.fft.ifftshift(f_mod)))
        
        # DCT poison
        f_dct = dct(dct(ch.T, norm='ortho').T, norm='ortho')
        zone = max(8, int(min(h, w) * 0.08))
        f_dct[1:zone, 1:zone] += np.random.normal(0, intensity * 5, (zone-1, zone-1))
        ch = idct(idct(f_dct.T, norm='ortho').T, norm='ortho')
        
        protected[:, :, c] = ch
    
    return (np.clip(protected, 0, 1) * 255).astype(np.uint8)


# Simple Gradio interface
demo = gr.Interface(
    fn=apply_ghost_protocol,
    inputs=[
        gr.Image(type="numpy", label="Upload Image"),
        gr.Slider(0.1, 1.0, value=0.4, label="Intensity")
    ],
    outputs=gr.Image(type="numpy", label="Protected"),
    title="👻 Ghost Protocol Phase 3",
    description="Phase-Shift + DCT Poison",
    theme=gr.themes.Soft(primary_hue="purple")
)

if __name__ == "__main__":
    print("Ghost Protocol Phase 3 - Minimal")
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
