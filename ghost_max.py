"""GHOST PROTOCOL v2.1 - BALANCED (Fixed phase shift)"""

import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter, sobel
from PIL import Image
import gradio as gr
import tempfile
import os

def apply_protection(image, intensity):
    if image is None:
        return None
    
    h, w = image.shape[:2]
    img = image.astype(np.float32) / 255.0
    protected = img.copy()
    
    # Skin detection
    r, g, b = img[:,:,0]*255, img[:,:,1]*255, img[:,:,2]*255
    cr = 128 + 0.5*r - 0.418688*g - 0.081312*b
    cb = 128 - 0.168736*r - 0.331264*g + 0.5*b
    skin = ((cr >= 130) & (cr <= 185) & (cb >= 70) & (cb <= 135)).astype(np.float32)
    skin = gaussian_filter(skin, sigma=10)
    
    # Edge detection
    gray = 0.299*img[:,:,0] + 0.587*img[:,:,1] + 0.114*img[:,:,2]
    edges = np.sqrt(sobel(gray,0)**2 + sobel(gray,1)**2)
    edges = edges / (edges.max() + 1e-10)
    
    # Amplification
    amp = 1.0 + skin * 2.0 + edges * 1.0  # Reduced from 3.0/2.0
    
    for c in range(3):
        ch = img[:, :, c].copy()
        
        # === PHASE SHIFT (Fixed - clamped) ===
        f = np.fft.fft2(ch)
        f_shift = np.fft.fftshift(f)
        mag = np.abs(f_shift)
        phase = np.angle(f_shift)
        
        # Create small random phase shift (max ±0.05 radians = ±3 degrees)
        np.random.seed(int(c * 1000 + h + w) % 2**31)  # Reproducible
        phase_noise = np.random.randn(h, w) * intensity * 0.02  # Very small
        phase_noise = np.clip(phase_noise, -0.1, 0.1)  # Hard limit
        phase += phase_noise
        
        f_mod = mag * np.exp(1j * phase)
        ch = np.real(np.fft.ifft2(np.fft.ifftshift(f_mod)))
        
        # === DCT POISON (Only low frequencies) ===
        f_dct = dct(dct(ch.T, norm='ortho').T, norm='ortho')
        
        lf_zone = max(8, int(min(h,w) * 0.08))
        poison_mag = intensity * 3  # Reduced from 20
        np.random.seed(int(c * 2000 + h + w) % 2**31)
        f_dct[1:lf_zone, 1:lf_zone] += np.random.normal(0, poison_mag, (lf_zone-1, lf_zone-1))
        
        ch = idct(idct(f_dct.T, norm='ortho').T, norm='ortho')
        
        # === SUBTLE TEXTURE ===
        x, y = np.meshgrid(np.arange(w), np.arange(h))
        pattern = np.sin(x*0.2 + y*0.25) * np.cos(x*0.15 - y*0.2) * intensity * 0.02
        ch += pattern
        
        # Apply with amplification
        perturbation = ch - img[:,:,c]
        protected[:,:,c] = img[:,:,c] + perturbation * amp
    
    return (np.clip(protected, 0, 1) * 255).astype(np.uint8)


demo = gr.Interface(
    fn=apply_protection,
    inputs=[
        gr.Image(type="numpy", label="Upload Image"),
        gr.Slider(0.1, 1.0, value=0.5, label="Intensity")
    ],
    outputs=gr.Image(type="numpy", label="Protected"),
    title="👻 GHOST PROTOCOL v2.1 - Balanced",
    description="Phase Shift (clamped) + DCT Poison + Texture + Skin Amp",
    theme=gr.themes.Soft(primary_hue="purple")
)

if __name__ == "__main__":
    print("GHOST PROTOCOL v2.1 - Balanced")
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
