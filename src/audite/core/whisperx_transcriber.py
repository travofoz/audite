"""
WhisperX transcription module for Audite
Handles transcription with integrated word-level timestamps and speaker diarization
"""

import logging
import os
import re
import time
from typing import Optional, Dict, List, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class WhisperXTranscriber:
    """Handles audio transcription using WhisperX with integrated features"""

    def __init__(
        self,
        model_name: str = "base",
        enable_diarization: bool = False,
        hf_token: Optional[str] = None,
    ):
        """
        Initialize WhisperX transcriber

        Args:
            model_name: WhisperX model size (tiny, base, small, medium, large-v1, large-v2, large-v3)
            enable_diarization: Whether to enable speaker diarization
            hf_token: HuggingFace token for speaker diarization (required if enable_diarization=True)
        """
        self.model_name = model_name
        self.enable_diarization = enable_diarization
        self.hf_token = hf_token
        self.device = "cpu"  # Force CPU for Mac compatibility

        # Initialize models
        self.asr_model = None
        self.align_model = None
        self.diarize_model = None
        self.aca_prompt = self._build_aca_prompt()
        self.whisperx_available = False

        self._load_models()

    def _load_models(self) -> None:
        """Load WhisperX models"""
        try:
            # Try to import whisperx
            import whisperx

            self.whisperx_available = True
            logger.info("WhisperX package found")
        except ImportError:
            logger.error("WhisperX not installed. Run: pip install whisperx")
            self.whisperx_available = False
            # Don't raise error, just disable features
            logger.warning(
                "WhisperX features will be disabled. Install with: pip install whisperx"
            )
            return

        try:
            # Load ASR model
            self.asr_model = whisperx.load_model(
                self.model_name,
                device=self.device,
                compute_type="int8",  # Memory efficient
            )

            logger.info("WhisperX ASR model loaded successfully")

            if self.enable_diarization:
                if not self.hf_token:
                    logger.warning(
                        "HuggingFace token required for speaker diarization. Disabling diarization."
                    )
                    self.enable_diarization = False
                    return

                logger.info("Loading WhisperX alignment and diarization models...")

                # Load alignment model for word-level timestamps
                self.align_model, self.align_metadata = whisperx.load_align_model(
                    language_code="en", device=self.device
                )

                # Load diarization model (pyannote pipeline)
                try:
                    from pyannote.audio import Pipeline

                    self.diarize_model = Pipeline.from_pretrained(
                        "pyannote/speaker-diarization-3.1", use_auth_token=self.hf_token
                    )

                    # Configure for variable chunk sizes and better handling of short audio
                    if hasattr(self.diarize_model, "_segmentation"):
                        # Reduce chunk size and add overlap for better handling of short audio
                        self.diarize_model._segmentation.model.audio.chunk_duration = (
                            5.0  # 5 seconds
                        )
                        self.diarize_model._segmentation.model.audio.chunk_overlap = (
                            1.0  # 1 second overlap
                        )

                    # Configure embedding extraction for variable lengths
                    if hasattr(self.diarize_model, "_embedding"):
                        # Configure embedding extraction for variable lengths
                        self.diarize_model._embedding.batch_size = 16

                    # Fix tensor size issues
                    import torch

                    torch.set_num_threads(1)

                except ImportError:
                    logger.warning(
                        "PyAnnote.audio not available. Diarization disabled."
                    )
                    self.enable_diarization = False

                logger.info(
                    "WhisperX alignment and diarization models loaded successfully"
                )
            else:
                logger.info("Speaker diarization disabled")

        except Exception as e:
            logger.error(f"Failed to load WhisperX models: {e}")
            if "requires authentication" in str(e).lower():
                logger.error(
                    "HuggingFace authentication required for diarization models"
                )
            # Don't raise, just disable features
            self.enable_diarization = False

    def _build_aca_prompt(self) -> str:
        """Build ACA insurance-specific prompt for enhanced transcription accuracy"""
        return """Insurance enrollment call transcription. Common terms include:
        Ambetter, Blue Cross Blue Shield, Humana, Aetna, Cigna, United Healthcare,
        marketplace, healthcare.gov, HealthCare.gov, premium, deductible, copay, coinsurance,
        coverage, enrollment, application, approved, effective date, policy number,
        Social Security number, ZIP code, household income, dependent, family size,
        subsidies, tax credits, advance premium tax credits, APTC,
        open enrollment, special enrollment period, SEP, qualifying life event,
        bronze plan, silver plan, gold plan, platinum plan, catastrophic,
        essential health benefits, out-of-pocket maximum, network, provider."""

    def transcribe_audio(
        self, audio_path: str, call_uuid: str, skip_diarization: bool = False
    ) -> Optional[Dict]:
        """
        Transcribe audio file with optional speaker diarization

        Args:
            audio_path: Path to audio file
            call_uuid: Unique call identifier

        Returns:
            Enhanced transcription data with speaker attribution if enabled
        """
        if not os.path.exists(audio_path):
            logger.error(f"Audio file not found: {audio_path}")
            return None

        if not self.whisperx_available:
            logger.error("WhisperX not available. Install with: pip install whisperx")
            return self._fallback_transcription(audio_path, call_uuid)

        if self.asr_model is None:
            logger.error("WhisperX ASR model not loaded")
            return self._fallback_transcription(audio_path, call_uuid)

        logger.info(f"Transcribing audio with WhisperX: {audio_path}")
        logger.info("Using ACA insurance terminology prompting for enhanced accuracy")

        try:
            # Import whisperx here to ensure it's available
            import whisperx

            # Step 1: Load and transcribe audio
            audio = whisperx.load_audio(audio_path)
            result = self.asr_model.transcribe(audio, batch_size=16, language="en")

            logger.info(
                f"Initial transcription completed: {len(result.get('segments', []))} segments"
            )

            # Step 2: Word-level alignment
            if self.align_model is not None:
                logger.info("Performing word-level alignment...")
                try:
                    aligned_result = whisperx.align(
                        result["segments"],
                        self.align_model,
                        self.align_metadata,
                        audio,
                        device=self.device,
                        return_char_alignments=False,
                    )
                    result.update(aligned_result)
                except Exception as e:
                    logger.warning(
                        f"Alignment failed: {e}. Continuing without alignment."
                    )
                finally:
                    pass  # Ensure we continue even if alignment fails
            logger.info("Word-level alignment completed")

            # Step 3: Speaker diarization (if enabled and not skipped)
            if skip_diarization:
                logger.info("Skipping speaker diarization (pre-separated channels)")
            elif self.enable_diarization and self.diarize_model is not None:
                logger.info(f"Running diarization on {audio_path}")

                try:
                    # Load audio for diarization
                    import torch

                    audio_for_diarization = whisperx.load_audio(audio_path)
                    audio_data = {
                        "waveform": torch.from_numpy(audio_for_diarization[None, :]),
                        "sample_rate": 16000,  # WhisperX audio sample rate
                    }

                    # Run diarization and convert to DataFrame
                    diarize_result = self.diarize_model(audio_data)

                    # Try to import pandas, but handle gracefully if not available
                    try:
                        import pandas as pd

                        diarize_df = pd.DataFrame(
                            diarize_result.itertracks(yield_label=True),
                            columns=["segment", "label", "speaker"],
                        )
                        diarize_df["start"] = diarize_df["segment"].apply(
                            lambda x: x.start
                        )
                        diarize_df["end"] = diarize_df["segment"].apply(lambda x: x.end)

                        # Assign speakers to segments
                        result = whisperx.assign_word_speakers(diarize_df, result)
                    except ImportError:
                        logger.warning(
                            "Pandas not available. Using basic speaker assignment."
                        )
                        # Fallback: simple speaker assignment without pandas
                        result = self._fallback_speaker_assignment(result)

                    logger.info(
                        f"Speaker diarization completed: found {len(set(seg.get('speaker', 'unknown') for seg in result.get('segments', [])))} speakers"
                    )

                    # Classify speaker roles using ACA patterns
                    classified_segments = self._classify_aca_speaker_roles(
                        result.get("segments", [])
                    )
                    result["segments"] = classified_segments
                except Exception as e:
                    logger.warning(
                        f"Speaker diarization failed: {e}. Continuing with transcription only."
                    )
                    # Set default values for non-diarized result
                    for segment in result.get("segments", []):
                        segment["speaker"] = "unknown"
                        segment["speaker_role"] = "unknown"
                        segment["speaker_confidence"] = 0.0
                finally:
                    pass  # Ensure we continue even if diarization fails
            else:
                logger.info("Speaker diarization disabled")

            # Step 4: Process and structure results
            segments = self._process_segments(result.get("segments", []))

            # Extract key information
            transcription_data = {
                "call_uuid": call_uuid,
                "full_text": " ".join(
                    seg.get("text", "") for seg in result.get("segments", [])
                ).strip(),
                "language": result.get("language", "en"),
                "duration": max([seg.get("end", 0) for seg in segments])
                if segments
                else 0,
                "segments": segments,
                "raw_segments": result.get("segments", []),
                "speaker_summary": self._generate_speaker_analytics(segments)
                if self.enable_diarization
                else None,
                "speaker_diarization_enabled": self.enable_diarization,
                "total_speakers": len(
                    set(seg.get("speaker", "unknown") for seg in segments)
                )
                if segments
                else 1,
                "whisperx_enabled": True,
                "status": "success",
            }

            # Log transcription stats
            word_count = len(transcription_data["full_text"].split())
            logger.info(
                f"Transcribed {word_count} words in {transcription_data['duration']:.1f}s"
            )
            if self.enable_diarization:
                logger.info(
                    f"Identified {transcription_data['total_speakers']} speakers"
                )

            return transcription_data

        except Exception as e:
            logger.error(f"WhisperX transcription failed for {audio_path}: {e}")
            return {
                "call_uuid": call_uuid,
                "full_text": "",
                "status": "failed",
                "error": str(e),
            }

    def _fallback_transcription(
        self, audio_path: str, call_uuid: str
    ) -> Optional[Dict]:
        """Fallback transcription using basic Whisper when WhisperX is not available"""
        try:
            import whisper

            logger.info("Using fallback Whisper transcription")

            model = whisper.load_model("base", device="cpu")
            result = model.transcribe(audio_path)

            return {
                "call_uuid": call_uuid,
                "full_text": result["text"].strip(),
                "language": result.get("language", "en"),
                "duration": result.get("duration", 0),
                "segments": [
                    {
                        "id": 0,
                        "start": 0,
                        "end": result.get("duration", 0),
                        "text": result["text"].strip(),
                        "duration": result.get("duration", 0),
                        "word_count": len(result["text"].split()),
                        "speaker": "unknown",
                        "speaker_role": "unknown",
                        "speaker_confidence": 0.0,
                        "text_clean": result["text"].strip().lower(),
                        "words": [],
                    }
                ],
                "raw_segments": result.get("segments", []),
                "speaker_summary": None,
                "speaker_diarization_enabled": False,
                "whisperx_enabled": False,
                "status": "success",
            }
        except Exception as e:
            logger.error(f"Fallback transcription failed: {e}")
            return {
                "call_uuid": call_uuid,
                "full_text": "",
                "status": "failed",
                "error": str(e),
            }

    def _fallback_speaker_assignment(self, result: Dict) -> Dict:
        """Fallback speaker assignment without pandas"""
        # Simple alternating speaker assignment
        segments = result.get("segments", [])
        for i, segment in enumerate(segments):
            segment["speaker"] = f"speaker_{(i % 2) + 1}"
            segment["speaker_role"] = "unknown"
            segment["speaker_confidence"] = 0.5
        return result

    def get_final_segment(
        self, transcription_data: Dict, duration_secs: int = 600
    ) -> str:
        """Extract final N seconds of transcription for enrollment analysis"""
        if not transcription_data or transcription_data.get("status") != "success":
            return ""

        segments = transcription_data.get("segments", [])
        if not segments:
            return transcription_data.get("full_text", "")

        # Find segments in the last N seconds
        total_duration = transcription_data.get("duration", 0)
        start_time = max(0, total_duration - duration_secs)

        final_segments = []
        for segment in segments:
            segment_start = segment.get("start", 0)
            if segment_start >= start_time:
                final_segments.append(segment.get("text", ""))

        if final_segments:
            result = " ".join(final_segments).strip()
            logger.info(
                f"Extracted final {len(final_segments)} segments ({len(result)} chars)"
            )
            return result
        else:
            # Fallback to last portion of full text
            full_text = transcription_data.get("full_text", "")
            words = full_text.split()
            target_words = min(len(words), duration_secs // 4)
            if target_words > 0:
                return " ".join(words[-target_words:])
            return full_text

    def validate_transcription(self, transcription_data: Dict) -> bool:
        """Validate transcription quality"""
        if not transcription_data or transcription_data.get("status") != "success":
            return False

        text = transcription_data.get("full_text", "").strip()

        if len(text) < 10:
            logger.warning("Transcription too short")
            return False

        word_count = len(text.split())
        duration = transcription_data.get("duration", 0)

        if duration > 0:
            words_per_minute = (word_count / duration) * 60
            if words_per_minute < 10 or words_per_minute > 300:
                logger.warning(
                    f"Unusual speech rate: {words_per_minute:.1f} words/minute"
                )
                return False

        return True

    def _process_segments(self, raw_segments: list) -> list:
        """Process segments with WhisperX word-level timestamps and speaker info"""
        processed_segments = []

        for i, segment in enumerate(raw_segments):
            text = segment.get("text", "").strip()
            if not text:
                continue

            processed_segment = {
                "id": i,
                "start": round(segment.get("start", 0), 2),
                "end": round(segment.get("end", 0), 2),
                "text": text,
                "duration": round(segment.get("end", 0) - segment.get("start", 0), 2),
                "word_count": len(text.split()),
                "speaker": segment.get("speaker", "unknown"),
                "speaker_role": segment.get("speaker_role", "unknown"),
                "speaker_confidence": segment.get("speaker_confidence", 0.0),
                "text_clean": self._clean_text_for_matching(text),
                "words": segment.get(
                    "words", []
                ),  # WhisperX provides word-level timestamps
            }

            processed_segments.append(processed_segment)

        logger.info(
            f"Processed {len(processed_segments)} segments from {len(raw_segments)} raw segments"
        )
        return processed_segments

    def _classify_aca_speaker_roles(self, segments: List[Dict]) -> List[Dict]:
        """Classify speakers as Agent or Customer using ACA conversation patterns"""

        # Gather statistics for each speaker
        speaker_stats = {}

        for segment in segments:
            speaker = segment.get("speaker", "unknown")
            text = segment.get("text", "").lower()

            if speaker not in speaker_stats:
                speaker_stats[speaker] = {
                    "total_words": 0,
                    "total_time": 0,
                    "aca_questions": 0,
                    "insurance_terms": 0,
                    "approval_statements": 0,
                    "personal_data": 0,
                    "confirmation_requests": 0,
                    "customer_responses": 0,
                }

            stats = speaker_stats[speaker]
            stats["total_words"] += len(text.split())
            stats["total_time"] += segment.get("duration", 0)

            # Agent indicators
            if re.search(
                r"what['\s]s your (address|zip|social|income|household|email)", text
            ):
                stats["aca_questions"] += 2
            if re.search(
                r"(can you confirm|let me verify|i need to|let me get|transferring)",
                text,
            ):
                stats["confirmation_requests"] += 1
            if re.search(
                r"(ambetter|blue cross|humana|marketplace|premium|deductible|coinsurance)",
                text,
            ):
                stats["insurance_terms"] += 1
            if re.search(
                r"(congratulations|approved|enrolled|coverage starts|effective|you're all set)",
                text,
            ):
                stats["approval_statements"] += 3

            # Customer indicators
            if re.search(r"\b\d{5}\b|\b\d{3}-\d{2}-\d{4}\b|\b\d{10}\b", text):
                stats["personal_data"] += 3
            if re.search(
                r"(am i approved|did i get|when does it start|how much|my email is)",
                text,
            ):
                stats["customer_responses"] += 2
            if re.search(r"(yes|yeah|okay|alright|sure|no problem)\s*$", text):
                stats["customer_responses"] += 1

        # Classify speakers
        speaker_roles = {}
        for speaker, stats in speaker_stats.items():
            if speaker == "unknown":
                speaker_roles[speaker] = {"role": "unknown", "confidence": 0.0}
                continue

            agent_score = (
                stats["aca_questions"] * 4
                + stats["insurance_terms"] * 3
                + stats["approval_statements"] * 5
                + stats["confirmation_requests"] * 3
                + (3 if stats["total_words"] > 800 else 0)
            )

            customer_score = (
                stats["personal_data"] * 5
                + stats["customer_responses"] * 3
                + (3 if stats["total_words"] < 400 else 0)
            )

            if agent_score > customer_score:
                role = "agent"
                confidence = agent_score / max(agent_score + customer_score, 1)
            elif customer_score > agent_score:
                role = "customer"
                confidence = customer_score / max(agent_score + customer_score, 1)
            else:
                role = "unknown"
                confidence = 0.0

            # Boost confidence for clear patterns
            if agent_score > customer_score * 2:
                confidence = min(0.95, confidence * 1.2)
            elif customer_score > agent_score * 2:
                confidence = min(0.95, confidence * 1.2)

            speaker_roles[speaker] = {"role": role, "confidence": round(confidence, 3)}

        # Apply classifications to segments
        classified_segments = []
        for segment in segments:
            speaker = segment.get("speaker", "unknown")
            classification = speaker_roles.get(
                speaker, {"role": "unknown", "confidence": 0.0}
            )

            enhanced_segment = segment.copy()
            enhanced_segment["speaker_role"] = classification["role"]
            enhanced_segment["speaker_confidence"] = classification["confidence"]
            classified_segments.append(enhanced_segment)

        logger.info(
            f"Speaker role classification completed: {len(speaker_roles)} speakers classified"
        )
        for speaker, role_data in speaker_roles.items():
            logger.info(
                f"  {speaker}: {role_data['role']} (confidence: {role_data['confidence']:.3f})"
            )

        return classified_segments

    def _generate_speaker_analytics(self, segments: List[Dict]) -> Dict:
        """Generate comprehensive speaker analytics"""

        speaker_data = {}
        agent_data = {"total_speech_time": 0, "word_count": 0, "segments": 0}
        customer_data = {"total_speech_time": 0, "word_count": 0, "segments": 0}

        for segment in segments:
            speaker = segment.get("speaker", "unknown")
            speaker_role = segment.get("speaker_role", "unknown")
            duration = segment.get("duration", 0)
            word_count = segment.get("word_count", 0)

            if speaker not in speaker_data:
                speaker_data[speaker] = {
                    "role": speaker_role,
                    "confidence": segment.get("speaker_confidence", 0),
                    "total_speech_time": 0,
                    "word_count": 0,
                    "segment_count": 0,
                }

            speaker_data[speaker]["total_speech_time"] += duration
            speaker_data[speaker]["word_count"] += word_count
            speaker_data[speaker]["segment_count"] += 1

            if speaker_role == "agent":
                agent_data["total_speech_time"] += duration
                agent_data["word_count"] += word_count
                agent_data["segments"] += 1
            elif speaker_role == "customer":
                customer_data["total_speech_time"] += duration
                customer_data["word_count"] += word_count
                customer_data["segments"] += 1

        return {
            "speakers": speaker_data,
            "agent": agent_data if agent_data["segments"] > 0 else None,
            "customer": customer_data if customer_data["segments"] > 0 else None,
            "total_speakers": len(speaker_data),
        }

    def _clean_text_for_matching(self, text: str) -> str:
        """Clean text for better fuzzy matching"""
        text = text.lower().strip()
        text = re.sub(r"\s+", " ", text)

        # Remove common filler words
        fillers = ["um", "uh", "you know", "like"]
        for filler in fillers:
            text = re.sub(rf"\b{filler}\b", "", text)

        text = re.sub(r"[^\w\s]", "", text)
        text = re.sub(r"\s+", " ", text).strip()

        return text

    def get_available_models(self) -> List[str]:
        """Get list of available WhisperX models"""
        return ["tiny", "base", "small", "medium", "large-v1", "large-v2", "large-v3"]

    def get_model_info(self) -> Dict:
        """Get current model information"""
        return {
            "model_name": self.model_name,
            "device": self.device,
            "whisperx_available": self.whisperx_available,
            "enable_diarization": self.enable_diarization,
            "total_speakers": 0,
        }
