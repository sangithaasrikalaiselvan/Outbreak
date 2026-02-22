"""
Audio processing service for CareFlow AI.

Uses Faster-Whisper for audio transcription (open-source, runs locally).
Supports both file uploads and real-time audio streaming.
"""

import os
from pathlib import Path
from typing import Optional

# Lazy load to avoid import errors if not installed
_whisper_model = None


def _get_whisper_model():
    """
    Lazy-load Faster-Whisper model.
    Uses 'base' model for balance of speed and accuracy.
    """
    global _whisper_model
    if _whisper_model is None:
        try:
            from faster_whisper import WhisperModel
            # Use 'base' for good balance; options: tiny, base, small, medium, large-v2
            # CPU mode for compatibility; change to 'cuda' if GPU available
            _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
        except ImportError:
            raise RuntimeError(
                "faster-whisper not installed. Run: pip install faster-whisper"
            )
    return _whisper_model


# Supported audio formats
SUPPORTED_AUDIO_FORMATS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mp4"}


def is_audio_file(file_path: str) -> bool:
    """Check if file is a supported audio format."""
    ext = Path(file_path).suffix.lower()
    return ext in SUPPORTED_AUDIO_FORMATS


def transcribe_audio(file_path: str, language: Optional[str] = None) -> str:
    """
    Transcribe audio file to text using Faster-Whisper.
    
    Args:
        file_path: Path to audio file
        language: Optional language code (e.g., 'en', 'es'). Auto-detected if None.
    
    Returns:
        Transcribed text string
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Audio file not found: {file_path}")
    
    if not is_audio_file(file_path):
        ext = Path(file_path).suffix.lower()
        raise ValueError(
            f"Unsupported audio format: {ext}. "
            f"Supported: {', '.join(SUPPORTED_AUDIO_FORMATS)}"
        )
    
    model = _get_whisper_model()
    
    # Transcribe with optional language hint
    segments, info = model.transcribe(
        file_path,
        language=language,
        beam_size=5,
        vad_filter=True,  # Filter out non-speech
    )
    
    # Combine all segments into single text
    transcribed_text = " ".join(segment.text.strip() for segment in segments)
    
    return transcribed_text


def transcribe_audio_realtime(audio_bytes: bytes, sample_rate: int = 16000) -> str:
    """
    Transcribe audio from raw bytes (for real-time/streaming use).
    
    Args:
        audio_bytes: Raw audio bytes (PCM format preferred)
        sample_rate: Audio sample rate (default 16kHz for speech)
    
    Returns:
        Transcribed text string
    """
    import tempfile
    import wave
    
    # Write bytes to temp WAV file (Whisper needs file input)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
        with wave.open(tmp_path, "wb") as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio_bytes)
    
    try:
        return transcribe_audio(tmp_path)
    finally:
        # Cleanup temp file
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


def process_audio_to_patient_input(file_path: str) -> dict:
    """
    End-to-end: Transcribe audio → Extract patient data.
    
    This function transcribes the audio and then uses the
    existing EMR extraction pipeline to parse clinical data.
    
    Args:
        file_path: Path to audio file
    
    Returns:
        Standardized PatientInput dict ready for ML pipeline
    """
    from app.services.emr_extraction_service import (
        parse_clinical_fields,
        normalize_to_patient_input
    )
    
    # Step 1: Transcribe audio to text
    transcribed_text = transcribe_audio(file_path)
    
    if not transcribed_text.strip():
        raise ValueError("No speech detected in audio file")
    
    # Step 2: Parse clinical fields from transcribed text
    parsed = parse_clinical_fields(transcribed_text)
    
    # Step 3: Normalize to ML-ready format
    patient_input = normalize_to_patient_input(parsed)
    
    # Add transcription metadata
    patient_input["_transcription"] = transcribed_text
    patient_input["_source"] = "AUDIO_UPLOAD"
    
    return patient_input
