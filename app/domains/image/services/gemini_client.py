"""
SSAFY GMS API 클라이언트
이미지 생성 로직 (DALL-E 3 via GMS)
"""
import base64
import asyncio
import logging
import httpx
from typing import Optional, Dict, Any
from PIL import Image
from io import BytesIO

from app.core.config.settings import settings

logger = logging.getLogger(__name__)


class GMSClient:
    def __init__(self):
        # GMS Key (기존 Gemini Key 재사용)
        self.api_key = settings.gemini_api_key
        # DALL-E 3 모델
        self.model_name = "dall-e-3"
        # GMS OpenAI Proxy Endpoint
        self.base_url = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/images/generations"
    
    def _create_payload(self, prompt: str, size: str = "1024x1024") -> Dict[str, Any]:
        """DALL-E 3 API 요청 페이로드 생성"""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "size": size,
            "quality": "standard",
            "n": 1,
            "response_format": "b64_json"  # Base64로 직접 수신
        }
        return payload
    
    def _call_dalle_api(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        GMS 프록시를 통한 DALL-E 3 API 호출
        """
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    self.base_url,
                    headers=headers,
                    json=payload
                )
                
                response.raise_for_status()
                return response.json()
            
        except httpx.HTTPStatusError as e:
            logger.error("GMS(DALL-E) API 호출 실패: %s", e)
            if e.response is not None:
                try:
                    logger.error("Error Response Body: %s", e.response.text)
                except Exception:
                    pass
            raise
        except httpx.RequestError as e:
            logger.error("GMS(DALL-E) 네트워크 오류: %s", e)
            raise

    def _extract_image_from_response(self, response_dict: Dict[str, Any]) -> Image.Image:
        """응답에서 이미지 추출"""
        try:
            data_list = response_dict.get("data", [])
            if not data_list:
                raise ValueError("응답에 data 필드가 비어있습니다.")
            
            first_item = data_list[0]
            b64_json = first_item.get("b64_json")
            
            if not b64_json:
                raise ValueError("응답에 b64_json 데이터가 없습니다.")
            
            image_bytes = base64.b64decode(b64_json)
            image = Image.open(BytesIO(image_bytes))
            
            if image.mode != "RGB":
                image = image.convert("RGB")
            
            return image
            
        except Exception as e:
             raise ValueError(f"이미지 데이터 처리 중 오류: {e}")

    async def generate_image(
        self,
        prompt: str,
        size: str = "1024x1024",
        style: Optional[str] = None
    ) -> Image.Image:
        try:
            # 스타일이 지정된 경우 프롬프트에 추가
            final_prompt = prompt
            if style:
                final_prompt = f"{prompt}, style: {style}"

            def _generate_sync():
                # DALL-E 3는 1024x1024부터 지원
                payload = self._create_payload(final_prompt, "1024x1024")
                response_dict = self._call_dalle_api(payload)
                return self._extract_image_from_response(response_dict)
            
            loop = asyncio.get_event_loop()
            image = await loop.run_in_executor(None, _generate_sync)
            
            logger.info("DALL-E 3 이미지 생성 완료: %s", final_prompt)
            return image
            
        except Exception as e:
            logger.error("이미지 생성 실패: %s", e, exc_info=True)
            raise Exception(f"이미지 생성에 실패했습니다: {str(e)}")
