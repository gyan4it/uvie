from uvie.application.config_loader import load_config
from uvie.adapters.mcp.server import UvieMCPServer
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.domain.ports import TaskRouter
from uvie.adapters.models.ollama_adapter import OllamaAdapter
from uvie.application.result_normalizer import DefaultResultNormalizer
from uvie.intelligence.cv import PillowColorAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

c = load_config('config.yaml')
class TR(TaskRouter):
    def route(self, request): return 'ollama'
    def supports(self, task): return task in ('image.analyze','visual_question')
    def capabilities(self): return {}
    def health_check(self): return {'status':'healthy'}
    def analyze_image(self, asset, question, options): raise NotImplementedError
    def analyze_video(self, asset, question, options): raise NotImplementedError
    def close(self): return None

adapter = OllamaAdapter(base_url=str(c.models.ollama.base_url), model_id=str(c.models.ollama.model_id), timeout_seconds=int(c.models.ollama.timeout_seconds))
img = ImageAnalysisService(TR(), DefaultResultNormalizer(), {'ollama': adapter})
col = ColorAnalysisService(PillowColorAnalyzer())
doc = DocumentAnalysisService(TesseractOCRAdapter())
srv = UvieMCPServer(img, col, doc, list(c.security.allowed_input_roots))
print('ok')
