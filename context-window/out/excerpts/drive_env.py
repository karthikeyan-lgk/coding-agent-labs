
    env = {
        "CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
        "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:26317",
        "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
        "OTEL_RESOURCE_ATTRIBUTES": f"lab=context_window,lab.plan={a.plan},lab.run={a.run}",
        "LAB_ARM": a.plan, "LAB_RUN": str(a.run), "LIMIT_METER_LOG": str(meter),
    }
    if a.window:
        env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = str(a.window)
    envs = " ".join(f"{k}={v}" for k, v in env.items())
