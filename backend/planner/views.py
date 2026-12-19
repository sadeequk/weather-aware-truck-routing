import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services.http import ExternalAPIError
from .services.planner import plan_trip as build_plan


@require_GET
def health(_request):
    return JsonResponse({"ok": True, "service": "lanesafe"})


@csrf_exempt
@require_POST
def plan_trip(request):
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Request body must be JSON"}, status=400)

    try:
        result = build_plan(payload)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except ExternalAPIError as exc:
        return JsonResponse({"error": str(exc)}, status=exc.status_code)
    except Exception as exc:  # pragma: no cover - last-resort API guard
        return JsonResponse({"error": f"Planning failed: {exc}"}, status=500)

    return JsonResponse(result)
