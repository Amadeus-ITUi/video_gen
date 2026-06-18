if __name__ == "__main__":
    try:
        from app.main import main
    except ModuleNotFoundError as exc:
        missing = exc.name or "dependency"
        print(
            f"[IMPORT ERROR] Missing required package: {missing}. "
            "Please run `pip install -r requirements.txt` first."
        )
        raise SystemExit(1) from exc

    raise SystemExit(main())
