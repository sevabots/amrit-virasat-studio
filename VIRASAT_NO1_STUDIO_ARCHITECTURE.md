# Amrit Virasat Studio — #1 World-Class Modular Audio Restoration & Multi-Layer Separation Architecture

> **Goal:** Build **Amrit Virasat (`~/Amrit_Virasat`)** into a #1 modular studio where **every specialist system works independently in its own way**, understands every layer of a recording (Lead Voice, Backing/Sangat, Beats/Tabla, Bass, Individual Melodic Instruments, Room Reverb, Noise/Defects), restores each layer with the exact tool built for that acoustic physics, and verifies every edit by objective meters + Blind A/B/C human ear tests.

---

## 1. Benchmark: World's #1 Audio Restoration & Mastering Studios & Their Techniques

| # | World-Class Studio / Tool | Signature Technique | Why It Matters for Amrit Virasat |
|---|---|---|---|
| 1 | **iZotope RX 11 Advanced** | **Chronological Surgical Chain**: Azimuth/Phase → De-clip → De-click/Crackle → De-hum → Spectral De-noise (*Learn* noise profile from pauses) → Dialogue Isolate → De-reverb → Spectral Recovery → Ambience Match | Never blast everything with one AI button. Each defect gets its own dedicated specialist in strict physical order. |
| 2 | **CEDAR Audio (DNS / Retouch / Cambridge)** *(Used by Abbey Road, BBC, National Archives)* | **Zero-Artifact Adaptive Noise Profiling + Retouch Spectral Painting + Residual Audition ("Listen to Removed Noise")** | The golden rule of archival audio: *listen to the noise you removed*. If you hear voice or instrument harmonics inside `noise_removed.wav`, you pushed too hard. |
| 3 | **Steinberg SpectraLayers Pro 11** | **Unmix-First, Restore-Per-Layer Workflow**: Unmix audio into separate visual spectral layers (Vocals, Drums, Bass, Piano, Guitar, Noise, Reverb, Crowds) → repair each layer separately → re-blend | Speech denoisers destroy Harmonium/Rabab; music denoisers leave tape hiss under Katha. Separating layers FIRST lets every specialist run on its exact target. |
| 4 | **Abbey Road / Sonic Solutions / Capstan (Celemony)** | **Wow & Flutter Stabilization (Pitch/Speed Drift Correction) BEFORE Denoising** | Old cassette & 78rpm tapes wobble in speed. If you denoise before fixing wow/flutter, steady hiss modulates and spectral subtraction fails. |
| 5 | **MVSEP 2025–2026 #1 Open-Source Leaderboard** | **Cascaded Specialist Ensembling** (`BS-RoFormer` → `Karaoke Mel-Band RoFormer` → `SCNet-XL` → `DrumSep 6-stem` → `HTDemucs 6s`) | No single neural network is #1 at every instrument. Chaining the #1 Vocal model + #1 Beat/Drum model + #1 6-stem model beats any single model by +2 to +4 dB SDR. |
| 6 | **MIT / Meta / Audio-AGI Open-Source Research (2025–2026)** | **Prompted & Query-by-Example Instrument Separation** (`AudioSep`, `Meta SAM-Audio`, `Banquet`) + **Flow-Matching Bandwidth Recovery** (`Resemble Enhance`) + **Deterministic WPE Dereverb** | Lets us isolate Gurmat / Indian classical instruments (`Tabla`, `Harmonium`, `Tanpura`, `Rabab`, `Dilruba`, `Taus`, `Sarangi`) that Western 4-stem models lump into `"other"`. |

---

## 2. The 6 Independent Modular Systems of Amrit Virasat

Every system has **one job**, a clean input/output contract, independent meters, and can be run standalone or orchestrated together by `VirasatConductor`.

```
Raw Audio ──► [System 1: Scene & Defect Brain]
                      │
                      ▼ (auto-routes ONLY needed systems)
              [System 2: Cascaded Multi-Layer Separator]
               ├── Layer A: Lead Voice (BS-RoFormer + Karaoke RoFormer)
               ├── Layer B: Backing Vocals / Sangat Chorus
               ├── Layer C: Beats / Tabla / Percussion (SCNet-XL + DrumSep 6s)
               ├── Layer D: Bass / Bayan Low-End
               ├── Layer E: Melodic Instruments (HTDemucs 6s: Guitar, Piano/Keys, Other)
               ├── Layer F: Sikh/Indian Custom Instruments (AudioSep / Banquet + instrument_refs/)
               ├── Layer G: Room Reverb / Hall Tail (WPE / Mel-Band RoFormer Dereverb)
               └── Layer H: Isolated Noise / Defect Residual (Auditionable!)
                      │
                      ▼ (each layer goes to ITS OWN specialist restorer!)
              [System 3: Per-Defect Chronological Restoration Rack]
               ├── Speech Specialist   (De-clip → De-click → De-hum → V4 Hybrid + Soft Sub-Floor Polish)
               ├── Beats Specialist    (NO De-click! Preserve transient attack + gentle stationary dehiss)
               ├── Melody Specialist   (Tonal-safe noise_judge.py — protects Tanpura/Harmonium overtones)
               ├── Space Specialist    (WPE deterministic dereverb / RoFormer Dereverb if RT60 >= 0.44)
               ├── Surgery Specialist  (SpectraLayers-style manual box paint-out via spectral_edit.py)
               └── Bandwidth Specialist (Optional Resemble Enhance 44.1kHz — Blind A/B gated)
                      │
                      ▼
              [System 4: Per-Layer Mixing, Acoustic Space & Mastering]
               (Independent Volume/EQ/Pan per layer, Auto-Leveler, Dragonfly Hall/Darbar VST3,
                -14 LUFS / -1.0 dBTP, Lossless 24-bit/48kHz Archival WAV Master)
                      │
                      ▼
              [System 5: Independent Quality Gate & Blind Ear-Test Verifier]
               (6-Criteria Scorecard, DNSMOS P.835, Syllable Preservation Guard <=0.5%,
                "Listen to Removed Noise" Audition, Blind A/B/C Player)
                      │
                      ▼
              [System 6: VirasatConductor Orchestrator & Layer Library]
               (One-click preset routing + full stem/layer recall + recipe JSON per track)
```

---

## 3. Detailed Module Map: What Already Exists vs. What We Will Build

### System 1 — Scene, Layer & Defect Brain (`engines/analysis/scene_brain.py`)
- **Already Exists:**
  - `engines/restore/voice_rescue.py::diagnose()` (DC, Clip %, Clicks, Hum 50/60 Hz, Noise floor, Reverb, Bandwidth)
  - `engines/analysis/instrument_tagger.py` (3-tier AST honest instrument classifier + `instrument_refs/` library for 12 Sikh/Indian instruments)
  - `engines/analysis/amrit_analyzer.py`, `raag_engine.py`, `sur_taal_map.py`
- **New Upgrades to Add:**
  1. **Scene Classifier:** Automatically labels every file as `Solo Katha / Speech`, `Kirtan (Voice + Tabla + Harmonium/Tanpura)`, `Full Song / Band`, `Gurdwara Live Hall`, or `Archival Cassette / 78rpm`.
  2. **12-Point Studio Meter Panel:** Adds **Wow & Flutter pitch-drift meter**, **Stereo Phase Correlation meter**, **Speech-Pause SNR & Residual Hiss meter**, and **Voice Preservation / Syllable Drop Guard** alongside existing meters.
  3. **Honest Recommendation Recipe:** Outputs an editable JSON plan saying *which* systems to turn ON/OFF (so no recording ever gets forced into one rigid preset).

### System 2 — Cascaded Multi-Layer Separator (`engines/analysis/layer_engine.py`)
- **Already Exists:**
  - `engines/analysis/stem_splitter.py` (basic 4-stem `htdemucs` + HPSS fallback)
  - `~/.amrit_models/audio-separator/` has **3 SOTA checkpoints already downloaded**:
    - `model_bs_roformer_ep_317_sdr_12.9755.ckpt` (#1 Vocals)
    - `denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt` (Denoise)
    - `dereverb_mel_band_roformer_anvuew_sdr_19.1729.ckpt` (Dereverb)
  - `.venv_ai` (`audio-separator 0.48.0`) natively supports `SCNet-XL`, `Karaoke MelBand Roformer`, `MDX23C DrumSep 6stem`, and `htdemucs_6s`!
- **New Upgrades to Add (Cascaded Multi-Stage Pipeline):**
  1. **Stage 2A — Voice Specialist:** `BS-RoFormer-Viperx-1297` (splits Voice vs Clean Instrumental).
  2. **Stage 2B — Lead vs Backing / Sangat Split:** `Karaoke MelBand Roformer` (splits Main Raagi/Katha voice from Chorus/Sangat/Harmonies).
  3. **Stage 2C — Beats / Percussion Specialist:** Run `SCNet-XL` (or `SCNet Large`) on the **Instrumental** (not raw mix!) for razor-sharp Tabla / Dholki / Drums + Bass + Melodic split.
  4. **Stage 2D — Sub-Beat Percussive Breakdown:** Optional `MDX23C DrumSep 6stem` on the Drums stem to isolate Kick/Bayan low-end thump vs Dayan/Snare crisp strokes vs Cymbals/Chhene.
  5. **Stage 2E — 6-Stem Melodic Split:** Run `htdemucs_6s` on the remaining Melodic layer to split Guitar / Plucked Strings, Piano / Keys / Harmonium-body, and Other Strings.
  6. **Stage 2F — Custom Sikh / Indian Instrument Extractor (Phase 2):** Integrate **AudioSep** (text prompt: `"tabla"`, `"harmonium"`, `"tanpura drone"`, `"rabab"`, `"crowd cough"`) and/or **Banquet** (Query-by-Example using clean reference clips already in `~/Amrit_Virasat/instrument_refs/`!).
  7. **Memory & Speed Discipline (16 GB Mac):** CPU-safe worker (`AMRIT_AI_CPU=1`, `AMRIT_AI_OVERLAP=2`) + `gpu_guard.py` check so it never fights resident `gemma4-12b` (`:8091`).

### System 3 — Per-Defect Chronological Restoration Rack (`engines/restore/`)
- **Already Exists:**
  - `voice_rescue.py`: `declip()` (`ffmpeg adeclip`), `pre_clean()` (DC/De-click/De-hum), **`hybrid_denoise()` (V4 Hybrid Defect Master)**, `blind_compare_3way()`, 24-bit/48kHz archival WAV export.
  - `noise_judge.py`: Tonal-protected stationary noise profiler + **removed noise layer output**!
  - `spectral_edit.py` + `studio/spectral_panel.py`: Manual spectrogram box repair/attenuate (iZotope RX / CEDAR Retouch style).
- **New Specialist Upgrades to Add:**
  1. **Sub-Floor Residual Polish (`subfloor_polish()`):** Directly solves the tiny residual background hiss heard on Katha Part 4! Runs AFTER V4 Hybrid as a gentle, frequency-adaptive **soft-knee pause attenuator (-6 to -9 dB max, slow 80ms/250ms release, multiband 2–10 kHz)** that smooths leftover whisper in pauses with **ZERO gating/pumping** and **0.0% syllables touched**.
  2. **Deterministic WPE Dereverb (`wpe_dereverb()`):** `nara_wpe` (pure mathematical Linear Prediction, zero neural voice coloration) — cleans room echo before/instead of heavy AI dereverb.
  3. **Wow & Flutter Speed Stabilizer (`wow_flutter_fix()`):** Tracks fundamental pitch/hum drift (50/60 Hz mains wander or steady drone wander) on old cassettes and resamples smoothly to lock pitch stability *before* denoising.
  4. **Beats & Melodic Layer Restorers:** Dedicated per-layer chains:
     - *Beats chain:* High-pass 28 Hz + gentle stationary hiss removal (De-click **OFF** so Tabla bols stay crisp).
     - *Melody chain:* `noise_judge.py` tonal-protected dehiss (`TONAL_MAX=0.15` protects Tanpura/Harmonium sustain).
  5. **Bandwidth / Clarity Recovery (`resemble_enhance` — Phase 3, Strict Opt-In):** 44.1 kHz Latent Flow Matching speech restorer, ONLY allowed via Blind A/B/C comparison so it never alters a speaker's natural voice identity.
  6. **SpectraLayers Visual Retouch Upgrades:** Add Harmonic Brush / Click-Drag Auto-Detect for coughs & mic thumps in `spectral_panel.py`.

### System 4 — Per-Layer Mixing, Acoustic Space & Mastering (`studio/pro_mixer.py`, `voice_rescue.py`)
- **Already Exists:** 6-knob DAW rack, Dragonfly Hall Reverb VST3 (Room/Darbar/Hall), Voice EQ, Auto-Leveler, `-14 LUFS / -1.0 dBTP`, Lossless 24-bit WAV master.
- **New Upgrades to Add:**
  - **Multi-Layer Mixer Strips:** Solo (`S`), Mute (`M`), Gain, 3-band EQ, Reverb Send, and per-layer Restoration toggle for every separated stem (Lead Voice, Backing, Beats, Bass, Melody, Custom Instrument, Room/Ambience).
  - **Hardware / Phone MIDI Control:** Map each layer fader + restoration strength knob to free MIDI / Web-OSC controller.

### System 5 — Independent Quality Gate & Blind Ear-Test Verifier (`engines/restore/quality_gate.py`)
- **Already Exists:** 6-Criteria Scorecard (`Noise Floor`, `Syllables Eaten`, `DNSMOS SIG/BAK/OVRL`, `Clip %`), `blind_compare_3way()` + `🎧 Blind A/B/C` UI button.
- **New Upgrades to Add:**
  1. **🔊 "Listen to Removed Noise" (`audition_removed_noise`)** *(CEDAR / iZotope Gold Standard)*: Always saves `<track>_removed_noise.wav` (`original - cleaned`) and adds a 1-click button in Studio so your ears instantly confirm ZERO voice/harmonium leaked into the trash!
  2. **Per-Stem Bleed Score (SDR Proxy):** Measures how clean each separated layer is (e.g., how much voice leaked into Instrumental or Tabla).
  3. **Automatic Safety Reject:** If `syllables_eaten > 0.5%` OR `DNSMOS SIG` drops by `> 0.15`, automatically flags warning and falls back to safer strength.

### System 6 — `VirasatConductor` Orchestrator (`engines/virasat_conductor.py`)
- Coordinates Systems 1–5 cleanly via modular pipelines:
  - **Mode A — Katha / Discourse Master:** `Scene Brain → De-clip → De-click → De-hum → V4 Hybrid + Sub-Floor Polish → WPE (if echo) → Auto-Leveler + Dragonfly 17% → Quality Gate + Removed-Noise Audit`
  - **Mode B — Kirtan / Gurbani Multi-Layer Master:** `Scene Brain → Cascaded Separator (BS-RoFormer + SCNet-XL + HTDemucs 6s + Custom Indian Instrument) → Per-Layer Restorers (Speech / Beats / Tonal Melody) → Multi-Layer Pro Mixer → Quality Gate`
  - **Mode C — Archival 78rpm / Cassette Rescue:** `Scene Brain → Wow/Flutter Fix → De-clip → De-click/Crackle → Harmonic De-hum → Spectral Surgery → Gentle Layer Restore → Archival 24-bit WAV`

---

## 4. Phased Build Plan (Priority Roadmap)

| Phase | What Gets Built | Immediate Impact |
|---|---|---|
| **Phase 1 (Immediate — Audio Perfection + Core Multi-Layer Engine)** | 1. **`subfloor_polish()`** (removes the tiny leftover background noise on Katha Part 4 with zero pumping/syllable loss) + Blind A/B ear test on Part 4.<br>2. **`🔊 Listen to Removed Noise` (`quality_gate.py`)** wired into `voice_rescue.py` & UI.<br>3. **`wpe_dereverb()` (`nara_wpe`)** deterministic de-reverb specialist.<br>4. **`LayerEngine` Cascaded Multi-Layer Separator (`engines/analysis/layer_engine.py`)**: `BS-RoFormer` (Voice) → `Karaoke Mel-Band RoFormer` (Lead/Backing) → `SCNet-XL` (Beats/Drums/Bass/Other) → `MDX23C DrumSep 6stem` (Sub-Beats) → `HTDemucs 6s` (Guitar/Piano/Other), integrated with `stems_panel.py`. | Eliminates Part 4's last 5% background hiss AND immediately upgrades Virasat to world-leading cascaded Voice + Beats + 6-Stem separation! |
| **Phase 2 (Sikh/Indian Instrument Isolation + Archival Restoration)** | 1. **Custom Instrument Extractor (`AudioSep` / `Banquet` Query-by-Example)** linked to `~/Amrit_Virasat/instrument_refs/` (Tabla, Harmonium, Tanpura, Rabab, Dilruba, Taus, Sarangi).<br>2. **`SceneBrain` (`scene_brain.py`)** auto-router + 12-point defect meters.<br>3. **`wow_flutter_fix()`** cassette speed-drift stabilizer.<br>4. **Per-Layer Specialist Restoration + Multi-Layer Mixer Strips** in Virasat UI. | Separate & restore every individual Indian instrument + Beats + Voice independently inside Virasat Studio! |
| **Phase 3 (AI Bandwidth Recovery + Spectral Surgery Pro)** | 1. **Optional `Resemble Enhance` 44.1 kHz recovery** (strictly Blind A/B/C gated).<br>2. **SpectraLayers-style Click/Cough Auto-Finder** inside `spectral_panel.py`.<br>3. **`VirasatConductor`** 1-click studio profiles (`Katha`, `Kirtan`, `Archival Cassette`, `Full Song`) + full batch re-clean of **Japji Sahib Katha Parts 6–76**. | Complete #1 Studio ecosystem ready to restore the entire Virasat archive & all 76 Katha parts. |
