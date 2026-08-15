def test_package_exposes_version():
    import django_anysms

    assert django_anysms.__version__ == "0.1.0"
