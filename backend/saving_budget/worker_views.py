"""Statement worker API (worker/ on the user's PC): take a job, post the answer. Bearer STATEMENT_WORKER_KEY."""

import hmac

from django.conf import settings
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from . import ai_reads


class WorkerKey(permissions.BasePermission):
    def has_permission(self, request, view):
        key = settings.STATEMENT_WORKER_KEY
        given = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return bool(key) and hmac.compare_digest(given.encode(), key.encode())


class WorkerView(APIView):
    authentication_classes = []
    permission_classes = [WorkerKey]
    throttle_classes = []


class NextJobView(WorkerView):
    def post(self, request):
        worker = str(request.data.get("worker") or "worker")
        return Response({"job": ai_reads.next_job(worker)})


class ResultSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["read", "analyze"])
    output = serializers.JSONField(required=False, allow_null=True)
    error = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    meta = serializers.DictField(required=False)


class JobResultView(WorkerView):
    def post(self, request, job_id):
        data = ResultSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        output = v.get("output") if isinstance(v.get("output"), dict) else None
        meta = v.get("meta") or {}
        clean_meta = {"model": str(meta.get("model") or "")[:40],
                      "duration_ms": int(meta["duration_ms"]) if str(meta.get("duration_ms") or "").isdigit() else None,
                      "cost_usd": round(float(meta["cost_usd"]), 4) if isinstance(meta.get("cost_usd"), (int, float)) else None}
        result = ai_reads.submit(job_id, v["kind"], output, v.get("error", ""), clean_meta)
        return Response({"result": result})
