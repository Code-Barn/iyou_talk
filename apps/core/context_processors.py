def geographic_context(request):
    return {"geographic_scope": getattr(request, "geographic_scope", None)}
