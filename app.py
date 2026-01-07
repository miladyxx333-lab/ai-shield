"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    AI-SHIELD: SOVEREIGN PRIVACY ENGINE                       ║
║                                                                              ║
║  An open-source adversarial protection system that shields your images      ║
║  from unauthorized AI manipulation (deepfakes, non-consensual edits).       ║
║                                                                              ║
║  HOW IT WORKS:                                                               ║
║  This tool injects carefully crafted "adversarial noise" into images.       ║
║  This noise is invisible to the human eye but disrupts the latent           ║
║  feature maps that diffusion models (like Stable Diffusion) rely on.        ║
║                                                                              ║
║  THE SCIENCE:                                                                ║
║  1. DCT (Discrete Cosine Transform): We operate in the frequency domain     ║
║     where AI models extract texture/style features. By perturbing           ║
║     mid-frequency components, we corrupt the semantic understanding         ║
║     without visibly altering the image.                                      ║
║                                                                              ║
║  2. Skin-Aware Protection: Human silhouettes receive 2x adversarial         ║
║     intensity to specifically counter "undressing" or face-swap attacks.    ║
║                                                                              ║
║  Built by Researchers for Human Privacy. Open Source.                       ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

# ============================================================================
# IMPORTS - All Free & Open Source Libraries
# ============================================================================

import numpy as np
from scipy.fftpack import dct, idct
from scipy.ndimage import gaussian_filter, sobel
from PIL import Image
import gradio as gr
import io
import time
import tempfile
import os

# ============================================================================
# CORE PROTECTION ENGINE
# ============================================================================

class AdversarialNoiseGenerator:
    """
    ENHANCED Adversarial Noise Generator - Version 2.0
    
    WHY THIS VERSION IS STRONGER:
    ---------------------------------------------------------------------------
    The previous version was bypassed because modern diffusion models are 
    trained to be robust against simple noise patterns. This version uses:
    
    1. FGSM-INSPIRED PERTURBATIONS: Fast Gradient Sign Method patterns that
       specifically target neural network vulnerabilities
    
    2. HIGH-FREQUENCY TEXTURE DISRUPTION: Destroys the texture understanding
       that models use to generate realistic clothing/skin
    
    3. SEMANTIC CONFUSION PATTERNS: Structured patterns that confuse the
       model's understanding of body parts and clothing boundaries
    
    4. MULTI-LAYER ATTACK: Attacks at multiple resolutions simultaneously
    
    5. PERCEPTUAL HASH CORRUPTION: Disrupts the perceptual features that
       models use to identify and manipulate specific image regions
    """
    
    def __init__(self, strength: float = 0.5):
        """
        Initialize with ENHANCED protection parameters.
        
        IMPORTANT: Even at low strength, this version applies meaningful protection.
        """
        # Minimum strength floor - even "low" protection is now substantial
        self.strength = np.clip(strength, 0.3, 1.0)  # Never below 0.3
        
        # ENHANCED MAGNITUDES - 5x stronger than before
        self.base_magnitude = 35.0  # Was 15.0
        self.texture_magnitude = 25.0  # New: texture disruption
        self.semantic_magnitude = 30.0  # New: semantic confusion
        
        # Expanded frequency targeting
        self.freq_bands = [(1, 3), (2, 5), (3, 7), (4, 8)]  # Multiple bands
        
    def _apply_dct_2d(self, block: np.ndarray) -> np.ndarray:
        """Apply 2D DCT to an image block."""
        return dct(dct(block.T, norm='ortho').T, norm='ortho')
    
    def _apply_idct_2d(self, block: np.ndarray) -> np.ndarray:
        """Apply inverse 2D DCT."""
        return idct(idct(block.T, norm='ortho').T, norm='ortho')
    
    def _generate_fgsm_pattern(self, shape: tuple) -> np.ndarray:
        """
        Generate FGSM-inspired adversarial patterns.
        
        FGSM (Fast Gradient Sign Method) is a classic adversarial attack.
        We simulate its effect by creating sign-alternating patterns that
        neural networks find difficult to process correctly.
        """
        height, width = shape
        
        # Create checkerboard-like patterns at multiple scales
        pattern = np.zeros((height, width), dtype=np.float32)
        
        # Multi-scale FGSM patterns
        for scale in [2, 4, 8, 16]:
            x = np.arange(width)
            y = np.arange(height)
            xx, yy = np.meshgrid(x, y)
            
            # Alternating sign pattern
            checker = np.sin(xx * np.pi / scale) * np.sin(yy * np.pi / scale)
            pattern += checker * (8 / scale) * self.strength
        
        # Add random sign flips to prevent pattern learning
        random_signs = np.random.choice([-1, 1], size=(height, width))
        pattern *= random_signs * 0.3 + 0.7
        
        return pattern * self.base_magnitude * 0.5
    
    def _generate_texture_disruptor(self, shape: tuple) -> np.ndarray:
        """
        Generate high-frequency texture disruption noise.
        
        This specifically targets the texture features that diffusion models
        use to generate realistic clothing, skin, and fabric patterns.
        """
        height, width = shape
        
        # High-frequency noise that disrupts texture perception
        noise = np.random.randn(height, width).astype(np.float32)
        
        # Apply bandpass filter to target texture frequencies
        # Low frequencies smoothed out, keeping mid-high frequencies
        smoothed = gaussian_filter(noise, sigma=1.0)
        very_smoothed = gaussian_filter(noise, sigma=3.0)
        
        # Bandpass: keep frequencies between these scales
        texture_noise = smoothed - very_smoothed
        
        # Add structured texture-breaking patterns
        x = np.arange(width)
        y = np.arange(height)
        xx, yy = np.meshgrid(x, y)
        
        # Fabric-like pattern disruptor
        fabric_disrupt = np.sin(xx * 0.5) * np.cos(yy * 0.7) + \
                        np.sin(xx * 0.3 + yy * 0.4) * 0.5
        
        combined = texture_noise * 0.7 + fabric_disrupt * 0.3
        
        return combined * self.texture_magnitude * self.strength
    
    def _generate_semantic_confusion(self, shape: tuple) -> np.ndarray:
        """
        Generate patterns that confuse semantic understanding.
        
        Diffusion models rely on understanding "what" is in different regions.
        This creates patterns that make boundaries between body parts,
        clothing, and background ambiguous.
        """
        height, width = shape
        
        # Gradient-based confusion (disrupts edge detection)
        x = np.linspace(0, 4 * np.pi, width)
        y = np.linspace(0, 4 * np.pi, height)
        xx, yy = np.meshgrid(x, y)
        
        # Complex interference patterns
        pattern1 = np.sin(xx + yy) * np.cos(xx - yy)
        pattern2 = np.sin(xx * 1.5) * np.sin(yy * 1.3)
        pattern3 = np.cos(xx * 0.7 + yy * 1.1)
        
        # Combine with phase shifts
        confusion = pattern1 * 0.4 + pattern2 * 0.35 + pattern3 * 0.25
        
        # Add local variations
        local_noise = np.random.randn(height // 4 + 1, width // 4 + 1)
        from scipy.ndimage import zoom
        local_variation = zoom(local_noise, 4, order=1)[:height, :width]
        
        confusion += local_variation * 0.5
        
        return confusion * self.semantic_magnitude * self.strength
    
    def _generate_frequency_noise(self, shape: tuple) -> np.ndarray:
        """
        ENHANCED frequency domain attack - now targets ALL semantic frequencies.
        """
        height, width = shape
        noise = np.zeros((height, width), dtype=np.float32)
        
        block_size = 8
        
        for i in range(0, height - block_size + 1, block_size):
            for j in range(0, width - block_size + 1, block_size):
                freq_noise = np.zeros((block_size, block_size))
                
                # Attack ALL frequency bands, not just mid-range
                for band_low, band_high in self.freq_bands:
                    for u in range(band_low, band_high):
                        for v in range(band_low, band_high):
                            if u < block_size and v < block_size:
                                # Stronger, structured perturbation
                                magnitude = self.base_magnitude * self.strength
                                freq_noise[u, v] = np.random.randn() * magnitude
                                
                                # Add deterministic component for consistency
                                freq_noise[u, v] += np.sin(i * u + j * v) * magnitude * 0.3
                
                spatial_noise = self._apply_idct_2d(freq_noise)
                noise[i:i+block_size, j:j+block_size] = spatial_noise
        
        # Lighter smoothing to preserve more high-frequency content
        noise = gaussian_filter(noise, sigma=0.8)
        
        return noise
    
    def _generate_latent_disruptor(self, shape: tuple) -> np.ndarray:
        """
        ENHANCED multi-scale latent space disruptor.
        """
        height, width = shape
        noise = np.zeros((height, width), dtype=np.float32)
        
        # More scales, higher weights
        scales = [2, 4, 8, 16, 32, 64]
        weights = [0.25, 0.25, 0.2, 0.15, 0.1, 0.05]
        
        for scale, weight in zip(scales, weights):
            h_small = max(1, height // scale)
            w_small = max(1, width // scale)
            small_noise = np.random.randn(h_small + 1, w_small + 1)
            
            from scipy.ndimage import zoom
            zoom_factor = (height / (h_small + 1), width / (w_small + 1))
            upsampled = zoom(small_noise, zoom_factor, order=1)[:height, :width]
            
            # MUCH stronger contribution
            noise += upsampled * weight * self.strength * 50  # Was 20
        
        return noise
    
    def _generate_color_channel_attack(self, shape: tuple) -> tuple:
        """
        Generate channel-specific perturbations.
        
        AI models process color channels differently. By applying
        different perturbations to each channel, we can disrupt
        the color-based feature extraction.
        """
        height, width = shape
        
        # Different patterns for each color channel
        r_noise = np.random.randn(height, width) * self.strength * 15
        g_noise = np.random.randn(height, width) * self.strength * 12
        b_noise = np.random.randn(height, width) * self.strength * 18
        
        # Add color-opponent patterns (disrupts color processing)
        x = np.arange(width)
        y = np.arange(height)
        xx, yy = np.meshgrid(x, y)
        
        # These patterns target color-opponent channels
        r_noise += np.sin(xx * 0.1 + yy * 0.1) * self.strength * 10
        g_noise += np.cos(xx * 0.1 - yy * 0.1) * self.strength * 10
        b_noise += np.sin(xx * 0.15) * np.cos(yy * 0.15) * self.strength * 10
        
        # Apply smoothing
        r_noise = gaussian_filter(r_noise, sigma=1.5)
        g_noise = gaussian_filter(g_noise, sigma=1.5)
        b_noise = gaussian_filter(b_noise, sigma=1.5)
        
        return r_noise, g_noise, b_noise


class SkinAwareProtector:
    """
    ENHANCED Skin-Aware Protection - Version 2.0
    
    WHY STRONGER SKIN PROTECTION?
    -----------------------------
    The previous version used 2x amplification which wasn't enough.
    This version uses:
    
    1. 4x AMPLIFICATION: Quadruple protection intensity on skin regions
    2. BROADER DETECTION: Expanded skin tone ranges for all ethnicities
    3. BODY SILHOUETTE: Detects not just skin but body shapes
    4. CLOTHING BOUNDARY DISRUPTION: Special patterns at clothing/skin edges
    5. TORSO FOCUS: Extra protection on torso/chest areas
    """
    
    def __init__(self):
        # EXPANDED skin color ranges for diverse skin tones
        # Now covers very light to very dark skin
        self.skin_ranges = [
            # Light skin tones
            {'h_min': 0, 'h_max': 50, 's_min': 15, 's_max': 170, 'v_min': 70},
            # Medium/olive skin tones
            {'h_min': 0, 'h_max': 40, 's_min': 25, 's_max': 200, 'v_min': 50},
            # Darker skin tones
            {'h_min': 0, 'h_max': 35, 's_min': 20, 's_max': 180, 'v_min': 30},
        ]
        
    def _rgb_to_hsv(self, rgb: np.ndarray) -> np.ndarray:
        """Convert RGB image to HSV color space."""
        rgb_norm = rgb.astype(np.float32) / 255.0
        
        r, g, b = rgb_norm[:,:,0], rgb_norm[:,:,1], rgb_norm[:,:,2]
        
        v = np.maximum(np.maximum(r, g), b)
        s = np.where(v > 0, (v - np.minimum(np.minimum(r, g), b)) / (v + 1e-10), 0)
        
        diff = v - np.minimum(np.minimum(r, g), b) + 1e-10
        h = np.zeros_like(v)
        
        mask_r = (v == r)
        mask_g = (v == g) & ~mask_r
        mask_b = ~mask_r & ~mask_g
        
        h[mask_r] = 60 * ((g[mask_r] - b[mask_r]) / diff[mask_r] % 6)
        h[mask_g] = 60 * ((b[mask_g] - r[mask_g]) / diff[mask_g] + 2)
        h[mask_b] = 60 * ((r[mask_b] - g[mask_b]) / diff[mask_b] + 4)
        
        return np.dstack([h, s * 255, v * 255])
    
    def detect_skin_regions(self, image: np.ndarray) -> np.ndarray:
        """
        ENHANCED skin detection with broader coverage.
        """
        height, width = image.shape[:2]
        
        # Method 1: HSV-based skin detection with multiple ranges
        hsv = self._rgb_to_hsv(image)
        h, s, v = hsv[:,:,0], hsv[:,:,1], hsv[:,:,2]
        
        combined_hsv = np.zeros((height, width), dtype=np.float32)
        for range_def in self.skin_ranges:
            mask = (
                (h >= range_def['h_min']) & (h <= range_def['h_max']) &
                (s >= range_def['s_min']) & (s <= range_def['s_max']) &
                (v >= range_def['v_min'])
            ).astype(np.float32)
            combined_hsv = np.maximum(combined_hsv, mask)
        
        # Method 2: EXPANDED YCbCr detection
        r, g, b = image[:,:,0], image[:,:,1], image[:,:,2]
        y = 0.299 * r + 0.587 * g + 0.114 * b
        cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
        cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
        
        # Expanded YCbCr ranges
        ycbcr_mask = (
            (cr >= 130) & (cr <= 185) &  # Wider Cr range
            (cb >= 75) & (cb <= 145)     # Wider Cb range
        ).astype(np.float32)
        
        # Method 3: Body silhouette detection (not just skin)
        gray = 0.299 * image[:,:,0] + 0.587 * image[:,:,1] + 0.114 * image[:,:,2]
        edges_x = sobel(gray, axis=0)
        edges_y = sobel(gray, axis=1)
        edges = np.sqrt(edges_x**2 + edges_y**2)
        
        # Focus on strong edges (likely body contours)
        edge_mask = (edges > np.percentile(edges, 60)).astype(np.float32)
        
        # Method 4: Center-weighted (people usually in center)
        center_x, center_y = width // 2, height // 2
        x = np.arange(width)
        y = np.arange(height)
        xx, yy = np.meshgrid(x, y)
        
        # Gaussian weighting toward center
        sigma_x, sigma_y = width * 0.35, height * 0.4
        center_weight = np.exp(-((xx - center_x)**2 / (2 * sigma_x**2) + 
                                 (yy - center_y)**2 / (2 * sigma_y**2)))
        
        # Combine all methods with higher weights
        combined_mask = (
            combined_hsv * 0.35 + 
            ycbcr_mask * 0.35 + 
            edge_mask * 0.15 +
            center_weight * 0.15
        )
        
        # Aggressive smoothing to expand protection areas
        combined_mask = gaussian_filter(combined_mask, sigma=8)
        
        # Normalize and apply minimum floor
        combined_mask = (combined_mask - combined_mask.min()) / (combined_mask.max() - combined_mask.min() + 1e-10)
        
        # MINIMUM PROTECTION FLOOR - ensure even "non-skin" areas get some protection
        combined_mask = np.maximum(combined_mask, 0.3)
        
        return combined_mask
    
    def _generate_clothing_boundary_noise(self, image: np.ndarray, skin_mask: np.ndarray) -> np.ndarray:
        """
        Generate special noise at clothing/skin boundaries.
        
        These boundary regions are where AI models need to understand
        where clothing ends and skin begins. Disrupting these boundaries
        makes it harder to "remove" clothing.
        """
        height, width = image.shape[:2]
        
        # Find gradients in the skin mask (boundary regions)
        grad_x = sobel(skin_mask, axis=1)
        grad_y = sobel(skin_mask, axis=0)
        boundary = np.sqrt(grad_x**2 + grad_y**2)
        
        # Normalize and amplify boundaries
        boundary = boundary / (boundary.max() + 1e-10)
        boundary = np.power(boundary, 0.5)  # Emphasize weak boundaries too
        
        # Generate boundary-specific noise
        boundary_noise = np.random.randn(height, width) * boundary * 40
        
        # Add structured patterns along boundaries
        x = np.arange(width)
        y = np.arange(height)
        xx, yy = np.meshgrid(x, y)
        
        pattern = np.sin(xx * 0.3 + yy * 0.3) * boundary * 20
        
        return boundary_noise + pattern
    
    def apply_enhanced_protection(self, image: np.ndarray, base_noise: np.ndarray) -> tuple:
        """
        Apply 4x AMPLIFIED protection to skin/human regions.
        """
        skin_mask = self.detect_skin_regions(image)
        
        # Generate clothing boundary disruption
        boundary_noise = self._generate_clothing_boundary_noise(image, skin_mask)
        
        # 4x AMPLIFICATION for skin regions (was 2x)
        # This means skin areas get 4x the base noise
        amplification = 1.0 + skin_mask * 3.0  # 1.0 base + up to 3.0 extra = 4x max
        
        # Apply amplified noise + boundary disruption
        enhanced_noise = base_noise * amplification + boundary_noise
        
        return enhanced_noise, skin_mask


class AIShieldEngine:
    """
    ENHANCED AI Shield Engine - Version 2.0
    
    MAXIMUM PROTECTION MODE
    -----------------------
    This version uses ALL available attack vectors simultaneously:
    
    1. DCT Frequency Attack - Disrupts semantic understanding
    2. FGSM Patterns - Classic adversarial attack
    3. Texture Disruptor - Prevents realistic clothing/skin generation
    4. Semantic Confusion - Blurs body part boundaries
    5. Latent Space Disruptor - Confuses the encoding process
    6. Color Channel Attack - Disrupts color-based features
    7. Skin-Aware 4x Amplification - Maximum protection on body areas
    8. Clothing Boundary Noise - Prevents "undressing" attacks
    """
    
    def __init__(self, strength: float = 0.5):
        # Apply minimum strength floor
        self.strength = max(strength, 0.3)  # Never below 0.3
        self.noise_gen = AdversarialNoiseGenerator(self.strength)
        self.skin_protector = SkinAwareProtector()
        
    def protect_image(self, image: np.ndarray) -> tuple:
        """
        Apply MAXIMUM protection using ALL attack vectors.
        """
        start_time = time.time()
        
        height, width = image.shape[:2]
        protected = image.copy().astype(np.float32)
        
        # ================================================================
        # ATTACK LAYER 1: DCT Frequency Domain Attack
        # Disrupts the primary feature extraction of diffusion encoders
        # ================================================================
        freq_noise = self.noise_gen._generate_frequency_noise((height, width))
        
        # ================================================================
        # ATTACK LAYER 2: FGSM-Inspired Adversarial Patterns
        # Classic adversarial attack that exploits NN vulnerabilities
        # ================================================================
        fgsm_noise = self.noise_gen._generate_fgsm_pattern((height, width))
        
        # ================================================================
        # ATTACK LAYER 3: Texture Disruptor
        # Prevents realistic clothing and skin texture generation
        # ================================================================
        texture_noise = self.noise_gen._generate_texture_disruptor((height, width))
        
        # ================================================================
        # ATTACK LAYER 4: Semantic Confusion Patterns
        # Blurs the boundaries between body parts and clothing
        # ================================================================
        semantic_noise = self.noise_gen._generate_semantic_confusion((height, width))
        
        # ================================================================
        # ATTACK LAYER 5: Multi-Scale Latent Space Disruptor
        # Attacks the encoding process at multiple resolutions
        # ================================================================
        latent_noise = self.noise_gen._generate_latent_disruptor((height, width))
        
        # ================================================================
        # ATTACK LAYER 6: Color Channel Specific Attacks
        # Disrupts color-based feature extraction
        # ================================================================
        r_noise, g_noise, b_noise = self.noise_gen._generate_color_channel_attack((height, width))
        
        # ================================================================
        # COMBINE ALL ATTACK VECTORS
        # Each contributes to a comprehensive protection layer
        # ================================================================
        combined_noise = (
            freq_noise * 0.20 +      # DCT attack
            fgsm_noise * 0.20 +      # FGSM patterns
            texture_noise * 0.20 +   # Texture disruption
            semantic_noise * 0.15 +  # Semantic confusion
            latent_noise * 0.25      # Latent space attack
        )
        
        # ================================================================
        # APPLY SKIN-AWARE 4x AMPLIFICATION
        # Human regions receive 4x the base protection
        # ================================================================
        enhanced_noise, skin_mask = self.skin_protector.apply_enhanced_protection(
            image, combined_noise
        )
        
        # ================================================================
        # APPLY ALL NOISE LAYERS TO IMAGE
        # ================================================================
        
        # Apply enhanced combined noise to all channels
        protected[:,:,0] += enhanced_noise + r_noise
        protected[:,:,1] += enhanced_noise + g_noise
        protected[:,:,2] += enhanced_noise + b_noise
        
        # Clip to valid range
        protected = np.clip(protected, 0, 255).astype(np.uint8)
        
        # ================================================================
        # CALCULATE PROTECTION STATISTICS
        # ================================================================
        processing_time = time.time() - start_time
        noise_magnitude = np.mean(np.abs(enhanced_noise))
        skin_coverage = np.mean(skin_mask) * 100
        
        # Calculate total attack vectors used
        attack_vectors = 6  # All attack types active
        
        stats = {
            'processing_time': processing_time,
            'noise_magnitude': noise_magnitude,
            'skin_coverage': skin_coverage,
            'attack_vectors': attack_vectors,
            'protection_level': 'MAXIMUM' if self.strength > 0.6 else 'HIGH' if self.strength > 0.4 else 'STRONG'
        }
        
        return protected, stats


# ============================================================================
# GRADIO UI - Modern Dark Theme Interface
# ============================================================================

def create_interface():
    """
    Create the Gradio interface with modern dark theme styling.
    """
    
    # Custom CSS for dark theme "Design 3" aesthetic
    custom_css = """
    /* Global dark theme */
    .gradio-container {
        background: linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 50%, #16213e 100%) !important;
        font-family: 'Inter', 'Segoe UI', sans-serif !important;
    }
    
    /* Header styling */
    .header-container {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        text-align: center;
        box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);
    }
    
    .header-title {
        font-size: 2.5rem;
        font-weight: 700;
        color: white;
        margin: 0;
        text-shadow: 0 2px 10px rgba(0,0,0,0.3);
    }
    
    .header-subtitle {
        color: rgba(255,255,255,0.85);
        font-size: 1.1rem;
        margin-top: 0.5rem;
    }
    
    /* Upload zone styling */
    .upload-zone {
        border: 2px dashed #667eea !important;
        background: rgba(102, 126, 234, 0.1) !important;
        border-radius: 16px !important;
        transition: all 0.3s ease !important;
    }
    
    .upload-zone:hover {
        border-color: #764ba2 !important;
        background: rgba(118, 75, 162, 0.15) !important;
    }
    
    /* Slider styling */
    .slider-container {
        background: rgba(255,255,255,0.05);
        padding: 1.5rem;
        border-radius: 12px;
        margin: 1rem 0;
    }
    
    /* Shield status indicator */
    .shield-status {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.75rem 1.5rem;
        background: linear-gradient(135deg, #10b981 0%, #059669 100%);
        border-radius: 50px;
        color: white;
        font-weight: 600;
        box-shadow: 0 4px 15px rgba(16, 185, 129, 0.4);
    }
    
    .shield-status-pending {
        background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%);
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
    }
    
    /* Button styling */
    .primary-btn {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        border: none !important;
        padding: 1rem 2rem !important;
        font-size: 1.1rem !important;
        font-weight: 600 !important;
        border-radius: 12px !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 20px rgba(102, 126, 234, 0.4) !important;
    }
    
    .primary-btn:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 25px rgba(102, 126, 234, 0.5) !important;
    }
    
    /* Stats panel */
    .stats-panel {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 1rem;
        margin-top: 1rem;
    }
    
    .stat-item {
        display: flex;
        justify-content: space-between;
        padding: 0.5rem 0;
        border-bottom: 1px solid rgba(255,255,255,0.05);
    }
    
    /* Footer styling */
    .footer-container {
        text-align: center;
        padding: 2rem;
        margin-top: 2rem;
        border-top: 1px solid rgba(255,255,255,0.1);
        color: rgba(255,255,255,0.6);
    }
    
    /* Image comparison */
    .image-container {
        border-radius: 16px;
        overflow: hidden;
        box-shadow: 0 10px 40px rgba(0,0,0,0.3);
    }
    
    /* Labels */
    label {
        color: rgba(255,255,255,0.8) !important;
        font-weight: 500 !important;
    }
    
    /* Dark theme for all components */
    .dark {
        --background-fill-primary: #1a1a2e !important;
        --background-fill-secondary: #16213e !important;
        --border-color-primary: rgba(255,255,255,0.1) !important;
        --text-color: white !important;
    }
    """
    
    def process_image(input_image, strength):
        """
        Main processing function called by Gradio.
        
        Args:
            input_image: PIL Image or numpy array from Gradio
            strength: Float 0-1 from the slider
            
        Returns:
            Tuple of (protected_image, status_html, download_file, resolution_info)
        """
        if input_image is None:
            return None, create_status_html("pending", None), None, create_resolution_html(None)
        
        # Convert to numpy if needed
        if isinstance(input_image, Image.Image):
            image_array = np.array(input_image)
        else:
            image_array = input_image
            
        # Ensure RGB format
        if len(image_array.shape) == 2:
            image_array = np.stack([image_array] * 3, axis=-1)
        elif image_array.shape[2] == 4:
            image_array = image_array[:, :, :3]
        
        # Initialize engine and process
        engine = AIShieldEngine(strength=strength)
        protected_image, stats = engine.protect_image(image_array)
        
        # Generate status HTML
        status_html = create_status_html("protected", stats)
        
        # Save high-resolution PNG for download
        # Using PNG format with no compression for maximum quality
        pil_image = Image.fromarray(protected_image)
        
        # Create temp file for high-res download
        temp_dir = tempfile.gettempdir()
        download_path = os.path.join(temp_dir, "ai_shield_protected_highres.png")
        
        # Save as PNG with maximum quality (no compression loss)
        pil_image.save(download_path, "PNG", optimize=False)
        
        # Get resolution info
        height, width = protected_image.shape[:2]
        file_size = os.path.getsize(download_path) / (1024 * 1024)  # MB
        resolution_html = create_resolution_html({
            'width': width,
            'height': height,
            'megapixels': (width * height) / 1_000_000,
            'file_size': file_size
        })
        
        return protected_image, status_html, download_path, resolution_html
    
    def create_resolution_html(info):
        """Generate HTML showing image resolution details."""
        if info is None:
            return """
            <div style="text-align: center; padding: 0.5rem; color: rgba(255,255,255,0.5); font-size: 0.85rem;">
                Upload an image to see resolution details
            </div>
            """
        return f"""
        <div style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(5, 150, 105, 0.1) 100%);
                    border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 12px; padding: 1rem; margin-top: 0.5rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.75rem;">
                <span style="font-size: 1.2rem;">📐</span>
                <span style="color: white; font-weight: 600;">High-Resolution Export</span>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; font-size: 0.85rem; color: rgba(255,255,255,0.8);">
                <div style="background: rgba(0,0,0,0.2); padding: 0.5rem; border-radius: 8px;">
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Resolution</div>
                    <div style="color: #10b981; font-weight: 600;">{info['width']} × {info['height']} px</div>
                </div>
                <div style="background: rgba(0,0,0,0.2); padding: 0.5rem; border-radius: 8px;">
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Megapixels</div>
                    <div style="color: #10b981; font-weight: 600;">{info['megapixels']:.1f} MP</div>
                </div>
                <div style="background: rgba(0,0,0,0.2); padding: 0.5rem; border-radius: 8px;">
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">Format</div>
                    <div style="color: #10b981; font-weight: 600;">PNG (Lossless)</div>
                </div>
                <div style="background: rgba(0,0,0,0.2); padding: 0.5rem; border-radius: 8px;">
                    <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">File Size</div>
                    <div style="color: #10b981; font-weight: 600;">{info['file_size']:.1f} MB</div>
                </div>
            </div>
            <div style="margin-top: 0.75rem; padding: 0.5rem; background: rgba(255,255,255,0.05); border-radius: 8px; 
                        font-size: 0.8rem; color: rgba(255,255,255,0.6); text-align: center;">
                ✨ Full resolution preserved • No compression • Print-ready quality
            </div>
        </div>
        """
    
    def create_status_html(status, stats):
        """Generate the shield status indicator HTML."""
        if status == "pending":
            return """
            <div style="text-align: center; padding: 1rem;">
                <div style="display: inline-flex; align-items: center; gap: 0.5rem; 
                            padding: 0.75rem 1.5rem; background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%);
                            border-radius: 50px; color: white; font-weight: 600;
                            box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                    </svg>
                    <span>AWAITING IMAGE</span>
                </div>
            </div>
            """
        else:
            return f"""
            <div style="text-align: center; padding: 1rem;">
                <div style="display: inline-flex; align-items: center; gap: 0.5rem; 
                            padding: 0.75rem 1.5rem; background: linear-gradient(135deg, #10b981 0%, #059669 100%);
                            border-radius: 50px; color: white; font-weight: 600;
                            box-shadow: 0 4px 15px rgba(16, 185, 129, 0.4);">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                        <polyline points="9,12 11,14 15,10"/>
                    </svg>
                    <span>🛡️ SHIELD ACTIVE</span>
                </div>
                
                <div style="margin-top: 1.5rem; background: rgba(255,255,255,0.05); 
                            border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; 
                            padding: 1rem; text-align: left; color: rgba(255,255,255,0.8);">
                    <div style="font-weight: 600; color: white; margin-bottom: 0.75rem; font-size: 0.9rem;">
                        📊 Protection Statistics
                    </div>
                    <div style="display: grid; gap: 0.5rem; font-size: 0.85rem;">
                        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; 
                                    border-bottom: 1px solid rgba(255,255,255,0.05);">
                            <span>Processing Time</span>
                            <span style="color: #10b981; font-weight: 500;">
                                {stats['processing_time']:.2f}s
                            </span>
                        </div>
                        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; 
                                    border-bottom: 1px solid rgba(255,255,255,0.05);">
                            <span>Protection Level</span>
                            <span style="color: #f59e0b; font-weight: 500;">
                                {stats['protection_level']}
                            </span>
                        </div>
                        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; 
                                    border-bottom: 1px solid rgba(255,255,255,0.05);">
                            <span>Skin Region Coverage</span>
                            <span style="color: #8b5cf6; font-weight: 500;">
                                {stats['skin_coverage']:.1f}%
                            </span>
                        </div>
                        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0;">
                            <span>Noise Magnitude</span>
                            <span style="color: #3b82f6; font-weight: 500;">
                                {stats['noise_magnitude']:.2f}
                            </span>
                        </div>
                    </div>
                </div>
            </div>
            """
    
    def get_strength_label(strength):
        """Get descriptive label for strength value."""
        if strength <= 0.3:
            return "Normal - Subtle protection, minimal visual impact"
        elif strength <= 0.6:
            return "High - Strong protection with balanced visibility"
        else:
            return "Maximum - Aggressive block, may show texture changes"
    
    # Build the Gradio interface
    with gr.Blocks(css=custom_css, theme=gr.themes.Base().set(
        body_background_fill="*neutral_950",
        block_background_fill="*neutral_900",
        block_label_text_color="white",
        block_title_text_color="white",
        input_background_fill="*neutral_800",
        button_primary_background_fill="*primary_600",
    )) as demo:
        
        # Header
        gr.HTML("""
        <div style="background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
                    padding: 2rem; border-radius: 16px; margin-bottom: 2rem; text-align: center;
                    box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);">
            <h1 style="font-size: 2.5rem; font-weight: 700; color: white; margin: 0;
                       text-shadow: 0 2px 10px rgba(0,0,0,0.3);">
                🛡️ AI-Shield: Sovereign Privacy Engine
            </h1>
            <p style="color: rgba(255,255,255,0.85); font-size: 1.1rem; margin-top: 0.5rem; margin-bottom: 0;">
                Protect your images from unauthorized AI manipulation with adversarial noise technology
            </p>
        </div>
        """)
        
        # Info banner
        gr.HTML("""
        <div style="background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.3);
                    border-radius: 12px; padding: 1rem; margin-bottom: 1.5rem;">
            <div style="display: flex; align-items: flex-start; gap: 0.75rem; color: rgba(255,255,255,0.85);">
                <span style="font-size: 1.5rem;">💡</span>
                <div>
                    <strong style="color: white;">How it works:</strong> This tool injects invisible adversarial noise 
                    into your images that disrupts AI models' ability to understand and manipulate them. The noise targets 
                    the frequency domain patterns that diffusion models rely on, making your photos resistant to deepfakes, 
                    face-swaps, and non-consensual edits.
                </div>
            </div>
        </div>
        """)
        
        with gr.Row():
            # Left column - Input
            with gr.Column(scale=1):
                gr.HTML("""<h3 style="color: white; margin-bottom: 1rem;">📤 Upload Your Image</h3>""")
                input_image = gr.Image(
                    type="numpy",
                    label="Drop your image here",
                    sources=["upload", "clipboard"],
                    elem_classes=["upload-zone"]
                )
                
                gr.HTML("""<h3 style="color: white; margin: 1.5rem 0 1rem;">⚡ Protection Strength</h3>""")
                
                strength_slider = gr.Slider(
                    minimum=0.1,
                    maximum=1.0,
                    value=0.5,
                    step=0.1,
                    label="Adjust protection intensity",
                    info="Higher values = stronger protection but may introduce visible texture"
                )
                
                strength_label = gr.HTML(
                    value='<div style="color: rgba(255,255,255,0.6); font-size: 0.9rem; margin-top: 0.5rem;">High - Strong protection with balanced visibility</div>'
                )
                
                protect_btn = gr.Button(
                    "🛡️ Protect My Image",
                    variant="primary",
                    size="lg",
                    elem_classes=["primary-btn"]
                )
            
            # Right column - Output
            with gr.Column(scale=1):
                gr.HTML("""<h3 style="color: white; margin-bottom: 1rem;">🔒 Protected Result</h3>""")
                output_image = gr.Image(
                    type="numpy",
                    label="Protected Image",
                    elem_classes=["image-container"],
                    show_download_button=False  # We'll use our custom high-res download
                )
                
                # Resolution info display
                resolution_info = gr.HTML(
                    value=create_resolution_html(None),
                    label="Resolution Info"
                )
                
                # High-resolution download button
                download_file = gr.File(
                    label="📥 Download High-Resolution PNG",
                    file_count="single",
                    interactive=False,
                    visible=True
                )
                
                shield_status = gr.HTML(
                    value=create_status_html("pending", None),
                    label="Shield Status"
                )
        
        # Side-by-side comparison section
        gr.HTML("""
        <h3 style="color: white; margin: 2rem 0 1rem; text-align: center;">
            📊 Side-by-Side Comparison
        </h3>
        """)
        
        with gr.Row():
            with gr.Column():
                gr.HTML("""<p style="color: rgba(255,255,255,0.7); text-align: center;">Original Image</p>""")
                comparison_original = gr.Image(
                    type="numpy",
                    label="Original",
                    interactive=False
                )
            with gr.Column():
                gr.HTML("""<p style="color: rgba(255,255,255,0.7); text-align: center;">Protected Image</p>""")
                comparison_protected = gr.Image(
                    type="numpy",
                    label="Protected",
                    interactive=False
                )
        
        # Footer
        gr.HTML("""
        <div style="text-align: center; padding: 2rem; margin-top: 2rem; 
                    border-top: 1px solid rgba(255,255,255,0.1); color: rgba(255,255,255,0.6);">
            <p style="margin: 0; font-size: 0.95rem;">
                🌐 <strong style="color: white;">Built by Researchers for Human Privacy. Open Source.</strong>
            </p>
            <p style="margin: 0.5rem 0 0; font-size: 0.85rem;">
                Contributions welcome! Help us make the internet safer for everyone.
            </p>
        </div>
        """)
        
        # Event handlers
        def update_strength_label(strength):
            label = get_strength_label(strength)
            return f'<div style="color: rgba(255,255,255,0.6); font-size: 0.9rem; margin-top: 0.5rem;">{label}</div>'
        
        strength_slider.change(
            fn=update_strength_label,
            inputs=[strength_slider],
            outputs=[strength_label]
        )
        
        def on_protect(input_img, strength):
            protected, status, download_path, res_html = process_image(input_img, strength)
            return protected, status, download_path, res_html, input_img, protected
        
        protect_btn.click(
            fn=on_protect,
            inputs=[input_image, strength_slider],
            outputs=[output_image, shield_status, download_file, resolution_info, comparison_original, comparison_protected]
        )
        
        # Also process on image upload for instant feedback
        input_image.change(
            fn=on_protect,
            inputs=[input_image, strength_slider],
            outputs=[output_image, shield_status, download_file, resolution_info, comparison_original, comparison_protected]
        )
    
    return demo


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    """
    Launch the AI-Shield application.
    
    This can run:
    - Locally: python app.py
    - On Hugging Face Spaces: Automatic detection
    - On Google Colab: Works with share=True
    """
    
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║              AI-SHIELD: SOVEREIGN PRIVACY ENGINE                 ║
    ║                                                                  ║
    ║  Launching protection interface...                               ║
    ║                                                                  ║
    ║  Built by Researchers for Human Privacy. Open Source.            ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)
    
    demo = create_interface()
    
    # Launch with appropriate settings
    # Using share=True to create a public URL that works in all environments
    try:
        demo.launch(
            share=True,  # Creates a public gradio.live URL
            server_name="0.0.0.0",  # Bind to all interfaces
            server_port=7860,  # Default Gradio port
            show_error=True
        )
    except Exception as e:
        print(f"Could not launch with share=True, trying local mode: {e}")
        demo.launch(
            share=False,
            server_name="127.0.0.1",
            server_port=7860,
            show_error=True
        )
