from django.shortcuts import render

# Create your views here.

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import TaskSerializer
from .scoring import score_tasks
import json
from urllib.parse import unquote_plus

class AnalyzeTasksView(APIView):
    def post(self, request):
        data = request.data
        tasks = data.get("tasks") or data
        if isinstance(tasks, dict) and "tasks" in tasks:
            tasks = tasks["tasks"]
        if not isinstance(tasks, list):
            return Response({"error":"Expecting a JSON array under 'tasks'."}, status=status.HTTP_400_BAD_REQUEST)
        strategy = data.get("strategy","smart_balance")
        custom_weights = data.get("weights")
        out = score_tasks(tasks, strategy=strategy, custom_weights=custom_weights)
        return Response(out)

class SuggestTasksView(APIView):
    """
    GET /api/tasks/suggest/?tasks=<urlencoded-json>&strategy=...
    For simplicity this endpoint accepts a 'tasks' query param which is a URL-encoded JSON array.
    """
    def get(self, request):
        tasks_param = request.query_params.get("tasks")
        if not tasks_param:
            return Response({"error":"Please provide tasks via the 'tasks' query param (urlencoded JSON array)."}, status=400)
        try:
            raw = json.loads(unquote_plus(tasks_param))
        except Exception as e:
            return Response({"error":"Could not parse tasks JSON: "+str(e)}, status=400)
        strategy = request.query_params.get("strategy","smart_balance")
        out = score_tasks(raw, strategy=strategy)
        top3 = out["results"][:3]
        # add reasons condensed
        suggestions = []
        for t in top3:
            suggestions.append({
                "id": t["id"],
                "title": t["title"],
                "score": t["score"],
                "explanation": t["explanation"]
            })
        return Response({"suggestions": suggestions, "weights": out["weights"], "cycles": out["cycles"]})

