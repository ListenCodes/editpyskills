from _bootstrap import load_runtime_module


if __name__ == "__main__":
    runtime = load_runtime_module()
    raise SystemExit(runtime.main([]))
