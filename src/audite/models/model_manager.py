"""
Model management and optimization for Audite
"""

import torch
import whisper
import threading
import time
import logging
import psutil
from typing import Dict, Optional, List, Any
from pathlib import Path
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ModelInfo:
    """Information about a loaded model"""
    name: str
    device: str
    memory_usage_mb: float
    load_time: float
    is_optimized: bool

class ModelManager:
    """Manages Whisper model loading, caching, and optimization"""
    
    def __init__(self, cache_dir: str = "models_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        
        self.models = {}
        self.model_info = {}
        self.current_model = None
        self.current_model_name = None
        
        self.device = self._detect_device()
        self.logger = logging.getLogger(__name__)
        
        # Performance tracking
        self.load_times = {}
        self.memory_usage = {}
        
        # Model warmup
        self.warmup_models = ["base", "small"]
        self.is_warming_up = False
        
        self.logger.info(f"ModelManager initialized with device: {self.device}")
    
    def _detect_device(self) -> str:
        """Detect optimal device for model execution"""
        if torch.cuda.is_available():
            try:
                # Check GPU memory
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                self.logger.info(f"GPU detected with {gpu_memory:.1f}GB memory")
                
                if gpu_memory >= 4:  # 4GB minimum for base model
                    return "cuda"
                else:
                    self.logger.warning("GPU memory insufficient, falling back to CPU")
                    return "cpu"
            except Exception as e:
                self.logger.error(f"GPU detection failed: {e}")
                return "cpu"
        else:
            self.logger.info("No GPU detected, using CPU")
            return "cpu"
    
    def load_model(self, model_name: str, force_reload: bool = False) -> bool:
        """Load Whisper model with caching and optimization"""
        if model_name in self.models and not force_reload:
            self.current_model = self.models[model_name]
            self.current_model_name = model_name
            self.logger.info(f"Using cached model: {model_name}")
            return True
        
        start_time = time.time()
        
        try:
            self.logger.info(f"Loading model: {model_name} on {self.device}")
            
            # Load model
            model = whisper.load_model(model_name, device=self.device)
            
            # Optimize model
            model = self._optimize_model(model)
            
            # Calculate memory usage
            memory_usage = self._calculate_model_memory(model)
            
            # Cache model
            self.models[model_name] = model
            self.model_info[model_name] = ModelInfo(
                name=model_name,
                device=self.device,
                memory_usage_mb=memory_usage,
                load_time=time.time() - start_time,
                is_optimized=True
            )
            
            self.current_model = model
            self.current_model_name = model_name
            
            load_time = time.time() - start_time
            self.load_times[model_name] = load_time
            self.memory_usage[model_name] = memory_usage
            
            self.logger.info(f"Model {model_name} loaded successfully in {load_time:.2f}s, "
                           f"using {memory_usage:.1f}MB memory")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load model {model_name}: {e}")
            return False
    
    def _optimize_model(self, model: whisper.Whisper) -> whisper.Whisper:
        """Optimize model for better performance"""
        try:
            # Convert to half precision if using CUDA
            if self.device == "cuda":
                try:
                    model = model.half()
                    self.logger.info("Model converted to half precision")
                except Exception as e:
                    self.logger.warning(f"Failed to convert model to half precision: {e}")
            
            # Set model to eval mode
            model.eval()
            
            # Disable gradient computation
            for param in model.parameters():
                param.requires_grad = False
            
            # Clear cache
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            return model
            
        except Exception as e:
            self.logger.error(f"Model optimization failed: {e}")
            return model
    
    def _calculate_model_memory(self, model: whisper.Whisper) -> float:
        """Calculate model memory usage in MB"""
        try:
            # Get process memory before and after model loading
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            # Estimate model memory (rough approximation)
            param_count = sum(p.numel() for p in model.parameters())
            if self.device == "cuda":
                # GPU memory usage (4 bytes per parameter for float32)
                estimated_mb = (param_count * 4) / 1024 / 1024
            else:
                # CPU memory usage
                estimated_mb = (param_count * 4) / 1024 / 1024
            
            return max(estimated_mb, memory_mb * 0.3)  # Rough estimate
            
        except Exception as e:
            self.logger.error(f"Failed to calculate model memory: {e}")
            return 0.0
    
    def warmup_models(self):
        """Warmup frequently used models in background"""
        if self.is_warming_up:
            return
        
        self.is_warming_up = True
        warmup_thread = threading.Thread(target=self._warmup_worker, daemon=True)
        warmup_thread.start()
        self.logger.info("Started model warmup")
    
    def _warmup_worker(self):
        """Background worker for model warmup"""
        for model_name in self.warmup_models:
            if model_name not in self.models:
                self.logger.info(f"Warming up model: {model_name}")
                self.load_model(model_name)
                time.sleep(1)  # Brief pause between models
        
        self.is_warming_up = False
        self.logger.info("Model warmup completed")
    
    def switch_model(self, model_name: str) -> bool:
        """Switch to different model"""
        if model_name == self.current_model_name:
            self.logger.info(f"Model {model_name} already active")
            return True
        
        self.logger.info(f"Switching from {self.current_model_name} to {model_name}")
        return self.load_model(model_name)
    
    def unload_model(self, model_name: str):
        """Unload model to free memory"""
        if model_name in self.models:
            del self.models[model_name]
            if model_name in self.model_info:
                del self.model_info[model_name]
            
            # Clear CUDA cache
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            self.logger.info(f"Unloaded model: {model_name}")
    
    def clear_cache(self, exclude_current: bool = True):
        """Clear model cache to free memory"""
        models_to_remove = []
        
        for name in list(self.models.keys()):
            if exclude_current and name == self.current_model_name:
                continue
            models_to_remove.append(name)
        
        for model_name in models_to_remove:
            self.unload_model(model_name)
        
        self.logger.info(f"Cleared cache for {len(models_to_remove)} models")
    
    def get_model_info(self, model_name: Optional[str] = None) -> Optional[ModelInfo]:
        """Get information about a model"""
        if model_name is None:
            model_name = self.current_model_name
        
        return self.model_info.get(model_name)
    
    def get_available_models(self) -> List[str]:
        """Get list of available model names"""
        return ["tiny", "base", "small", "medium", "large"]
    
    def get_loaded_models(self) -> List[str]:
        """Get list of loaded models"""
        return list(self.models.keys())
    
    def get_current_model(self) -> Optional[str]:
        """Get current model name"""
        return self.current_model_name
    
    def get_device_info(self) -> Dict[str, Any]:
        """Get device information"""
        info = {
            "device": self.device,
            "is_cuda": self.device == "cuda",
            "cuda_available": torch.cuda.is_available()
        }
        
        if torch.cuda.is_available():
            info.update({
                "cuda_device_count": torch.cuda.device_count(),
                "cuda_current_device": torch.cuda.current_device(),
                "cuda_device_name": torch.cuda.get_device_name(),
                "cuda_memory_allocated": torch.cuda.memory_allocated() / 1024**3,  # GB
                "cuda_memory_reserved": torch.cuda.memory_reserved() / 1024**3,  # GB
                "cuda_max_memory": torch.cuda.get_device_properties(0).total_memory / 1024**3  # GB
            })
        
        return info
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        stats = {
            "loaded_models": len(self.models),
            "current_model": self.current_model_name,
            "device": self.device,
            "is_warming_up": self.is_warming_up
        }
        
        if self.load_times:
            stats["load_times"] = self.load_times.copy()
        
        if self.memory_usage:
            stats["memory_usage"] = self.memory_usage.copy()
        
        # Current model info
        if self.current_model_name:
            current_info = self.get_model_info()
            if current_info:
                stats["current_model_info"] = {
                    "name": current_info.name,
                    "device": current_info.device,
                    "memory_usage_mb": current_info.memory_usage_mb,
                    "load_time": current_info.load_time,
                    "is_optimized": current_info.is_optimized
                }
        
        return stats
    
    def benchmark_model(self, model_name: str, sample_audio_path: Optional[str] = None) -> Dict[str, float]:
        """Benchmark model performance"""
        if model_name not in self.models:
            if not self.load_model(model_name):
                return {"error": "Failed to load model"}
        
        model = self.models[model_name]
        
        try:
            # Create dummy audio if none provided
            if sample_audio_path is None:
                import numpy as np
                sample_audio = np.random.randn(16000).astype(np.float32)  # 1 second of noise
            else:
                # Load actual audio file
                import librosa
                sample_audio, _ = librosa.load(sample_audio_path, sr=16000)
            
            # Warmup
            for _ in range(3):
                _ = model.transcribe(sample_audio[:16000])
            
            # Benchmark
            times = []
            for _ in range(5):
                start_time = time.time()
                result = model.transcribe(sample_audio[:16000])
                times.append(time.time() - start_time)
            
            import numpy as np
            return {
                "avg_time": np.mean(times),
                "min_time": np.min(times),
                "max_time": np.max(times),
                "std_time": np.std(times),
                "rtf": np.mean(times) / 1.0,  # Real-time factor for 1 second audio
                "throughput": 1.0 / np.mean(times)  # Transcriptions per second
            }
            
        except Exception as e:
            self.logger.error(f"Benchmark failed for {model_name}: {e}")
            return {"error": str(e)}
    
    def get_model_recommendations(self) -> List[str]:
        """Get model recommendations based on available resources"""
        recommendations = []
        
        # Check GPU memory
        if self.device == "cuda":
            try:
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                
                if gpu_memory >= 8:
                    recommendations.extend(["medium", "large"])
                elif gpu_memory >= 6:
                    recommendations.append("small")
                elif gpu_memory >= 4:
                    recommendations.append("base")
                else:
                    recommendations.append("tiny")
                    
            except:
                recommendations.append("base")
        else:
            # CPU recommendations
            recommendations.append("base")
            recommendations.append("small")
        
        return recommendations
    
    def cleanup(self):
        """Cleanup resources"""
        # Clear all models
        self.clear_cache(exclude_current=False)
        
        # Clear CUDA cache
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        self.logger.info("ModelManager cleanup completed")