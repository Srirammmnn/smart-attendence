"""
API Views for Advanced Liveness Detection
Provides REST endpoints for liveness checking
"""

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import cv2
import numpy as np
import base64
import json

from .services.liveness_advanced import advanced_liveness_detector


@csrf_exempt
@require_http_methods(["POST"])
def check_liveness_api(request):
    """
    API endpoint for liveness detection
    
    POST /api/liveness/check/
    
    Request body (JSON):
    {
        "image": "base64_encoded_image",
        "require_challenge": false,
        "reset": false
    }
    
    Response (JSON):
    {
        "is_live": bool,
        "confidence": float,
        "reason": str,
        "details": {...}
    }
    """
    try:
        # Parse request
        data = json.loads(request.body)
        
        # Get image
        if 'image' not in data:
            return JsonResponse({
                'error': 'Missing image data'
            }, status=400)
        
        # Decode base64 image
        image_data = base64.b64decode(data['image'])
        nparr = np.frombuffer(image_data, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            return JsonResponse({
                'error': 'Invalid image data'
            }, status=400)
        
        # Get options
        require_challenge = data.get('require_challenge', False)
        reset = data.get('reset', False)
        
        # Reset if requested
        if reset:
            advanced_liveness_detector.reset()
        
        # Perform liveness detection
        result = advanced_liveness_detector.detect_liveness(
            frame, 
            require_challenge=require_challenge
        )
        
        # Return result
        return JsonResponse(result.to_dict())
        
    except json.JSONDecodeError:
        return JsonResponse({
            'error': 'Invalid JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def liveness_status_api(request):
    """
    Get current liveness detector status
    
    GET /api/liveness/status/
    
    Response (JSON):
    {
        "enabled": bool,
        "elapsed_time": float,
        "frame_count": int,
        "total_blinks": int,
        "challenge_active": bool,
        "confidence_stats": {...}
    }
    """
    try:
        status = advanced_liveness_detector.get_status()
        return JsonResponse(status)
    except Exception as e:
        return JsonResponse({
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def liveness_reset_api(request):
    """
    Reset liveness detector
    
    POST /api/liveness/reset/
    
    Response (JSON):
    {
        "success": bool,
        "message": str
    }
    """
    try:
        advanced_liveness_detector.reset()
        return JsonResponse({
            'success': True,
            'message': 'Liveness detector reset successfully'
        })
    except Exception as e:
        return JsonResponse({
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def liveness_challenge_api(request):
    """
    Initiate head pose challenge
    
    POST /api/liveness/challenge/
    
    Response (JSON):
    {
        "challenge": str,
        "instruction": str
    }
    """
    try:
        instruction = advanced_liveness_detector.pose_estimator.initiate_challenge()
        challenge_type = advanced_liveness_detector.pose_estimator.challenge_type
        
        return JsonResponse({
            'challenge': challenge_type,
            'instruction': instruction
        })
    except Exception as e:
        return JsonResponse({
            'error': str(e)
        }, status=500)
