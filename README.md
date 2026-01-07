# 🏆 AI-Shield vs Grok: Post-Mortem Report

## 🎯 Resultado Final

```
╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║                        🏆 GANADOR: GROK (xAI)                                ║
║                                                                               ║
║   Después de 10+ versiones y múltiples estrategias de ataque adversarial,    ║
║   Grok demostró ser robusto contra todos los intentos de protección.         ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
```

---

## 📋 Resumen del Experimento

**Objetivo:** Crear una herramienta open-source que proteja imágenes de humanos contra manipulación no consentida por IA (específicamente Grok/Stable Diffusion).

**Fecha:** 6-7 de Enero, 2026

**Duración:** ~6 horas de desarrollo iterativo

**Resultado:** ❌ No se logró protección efectiva que sea simultáneamente invisible y resistente.

---

## 📊 Versiones Desarrolladas

| Versión | Técnicas | Resultado vs Grok |
|---------|----------|-------------------|
| **v1** | DCT básico + ruido gaussiano | ❌ Bypasseado fácilmente |
| **v2** | DCT agresivo + 6 capas de ataque | ❌ Imagen visiblemente destruida |
| **v3** | Enmascaramiento perceptual | ❌ Invisible pero inefectivo |
| **v4** | Multi-vector híbrido (DCT + FGSM + texture) | ❌ Bypasseado |
| **v5** | **PyTorch MI-FGSM + DI-FGSM** | ⚠️ Protegió 1 sujeto (centro) |
| **v6** | Full image uniform protection | ❌ Bypasseado |
| **v7** | Nuclear (3 ataques combinados + perceptual) | ❌ Bypasseado |
| **v8** | David's Stone (sparse precision attack) | ❌ Bypasseado |
| **Ghost v1** | LF-DCT + Semantic Cloak + Phase Shift + Skin Shield | ⚠️ Éxito parcial pero VISIBLE |
| **Ghost v2** | Maximum Aggression | ❌ Destruyó la imagen |
| **Ghost v2.1** | Balanced (clamped phase shift) | ❌ Bypasseado |

---

## � Técnicas Implementadas

### 1. Ataques en Dominio de Frecuencia

```python
# DCT (Discrete Cosine Transform)
f = dct(dct(channel.T, norm='ortho').T, norm='ortho')
f[:poison_zone, :poison_zone] += poison  # Low-frequency attack
```

**Resultado:** Las frecuencias bajas sobreviven compresión JPEG, pero Grok las filtra.

### 2. Ataques de Fase (Fourier)

```python
# Phase shift
f_transform = np.fft.fft2(channel)
magnitude = np.abs(f_transform)
phase = np.angle(f_transform)
phase += intensity * np.sin(magnitude * 0.1)  # Phase disruption
```

**Resultado:** Efectivo pero causa destrucción visible de la imagen.

### 3. Ataques Adversariales Neuronales

```python
# MI-FGSM (Momentum Iterative FGSM)
for i in range(iterations):
    loss = -MSE(features_adv, features_orig)
    loss.backward()
    momentum = 0.9 * momentum + grad / grad.norm()
    x_adv += alpha * momentum.sign()
```

**Resultado:** Logró proteger parcialmente (1 sujeto en el centro).

### 4. Semantic Cloaking

```python
# Shift latent away from 'Human' class
human_logits = model(image)[:, human_classes].mean()
ghost_logits = model(image)[:, ghost_classes].mean()
loss = human_logits - ghost_logits
```

**Resultado:** No transfirió efectivamente a Grok.

### 5. Skin Shield (Amplificación en piel)

```python
# YCbCr skin detection
cr = 128 + 0.5*r - 0.418688*g - 0.081312*b
cb = 128 - 0.168736*r - 0.331264*g + 0.5*b
skin_mask = (cr in [130,185]) & (cb in [70,135])
amplification = 1.0 + skin_mask * 3.0  # 4x in skin
```

**Resultado:** Aumentó la protección en áreas de piel pero no fue suficiente.

---

## 🧠 Análisis: ¿Por Qué Grok Ganó?

### 1. Robustez Industrial
Grok está entrenado en **billones de imágenes**, incluyendo:
- Imágenes con ruido
- Imágenes comprimidas
- Imágenes con artefactos
- Imágenes adversarialmente perturbadas (posiblemente)

### 2. Recursos Asimétricos
```
Grok: Clusters de GPUs, meses de entrenamiento
Nosotros: MacBook, Python, 6 horas
```

### 3. Denoising Inherente
Los modelos de difusión **literalmente hacen denoising** - nuestro "veneno" es solo más ruido para filtrar.

### 4. Arquitectura Desconocida
No tenemos acceso al encoder de Grok. Nuestros ataques en ResNet50 no transfieren completamente.

### 5. El Dilema Invisibilidad vs Efectividad
```
Invisible + Efectivo = Imposible (con herramientas actuales)
Visible + Efectivo = Posible pero no práctico
Invisible + Inefectivo = Lo que logramos
```

---

## 📚 Lecciones Aprendidas

### Lo que SÍ funciona (parcialmente):
1. **Ataques neuronales con gradientes reales** (MI-FGSM)
2. **Ataques de fase Fourier** (pero destruyen la imagen)
3. **Amplificación en regiones de piel**

### Lo que NO funciona:
1. Ruido gaussiano simple
2. Patrones predecibles (sin/cos)
3. Ataques de frecuencia sin gradientes
4. Transferencia cross-model limitada

### Herramientas que PODRÍAN funcionar mejor:
1. **Glaze/Nightshade** - Usan modelos pesados de ML
2. **PhotoGuard** - Requiere acceso al modelo objetivo
3. **Anti-DreamBooth** - Específico para fine-tuning

---

## 🛠️ Stack Tecnológico Utilizado

```
- Python 3.9
- NumPy 2.0.2
- SciPy (fftpack, ndimage)
- PyTorch 2.8.0
- torchvision 0.23.0
- OpenCV 4.12.0
- Gradio 4.44.1
- PIL/Pillow 10.4.0
```

---

## 📁 Archivos del Proyecto

```
ai-image-shield/
├── app.py              # Versión original
├── app_v3.py           # Perceptual masking
├── app_v4.py           # Multi-vector
├── app_v5.py           # PyTorch MI-FGSM (mejor resultado)
├── app_v6.py           # Full image uniform
├── app_v7.py           # Nuclear
├── app_v8_david.py     # Sparse precision
├── app_final.py        # Feature-level attack
├── ghost_protocol.py   # Ghost Protocol v1 (éxito parcial visible)
├── ghost_phase3.py     # Phase 3 implementation
├── ghost_final.py      # Merged version
├── ghost_minimal.py    # Minimal gr.Interface
├── ghost_max.py        # Maximum aggression / v2.1 balanced
├── requirements.txt    # Dependencies
└── README.md           # Este informe
```

---

## 🔮 Conclusiones

### Para la Comunidad Open Source:

La protección adversarial contra modelos de difusión industriales es un **problema de investigación abierto y no resuelto**. Las soluciones simples basadas en:

- Ruido matemático (DCT, FFT)
- Perturbaciones sin gradientes
- Ataques black-box transferibles

**No son suficientes** contra modelos bien entrenados como Grok.

### Recomendaciones:

1. **No confíes en herramientas simples** de "protección de imágenes"
2. **La mejor protección es no publicar** imágenes sensibles
3. **Acciones legales** son más efectivas que protección técnica
4. **Watermarks visibles** funcionan mejor que perturbaciones invisibles

---

## 🏅 Créditos

**Desarrollado por:** Claude (Anthropic) + Usuario

**Oponente victorioso:** Grok (xAI)

**Fecha:** 7 de Enero, 2026

---

## 📜 Licencia

MIT License - Este código es educativo y de investigación.

**Disclaimer:** Este proyecto demuestra las limitaciones actuales de la protección adversarial. No garantiza protección efectiva contra IA.

---

```
╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║  "David lanzó su piedra, pero Goliath la atrapó."                            ║
║                                                                               ║
║  - Post-mortem de AI-Shield vs Grok, 2026                                    ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
```
