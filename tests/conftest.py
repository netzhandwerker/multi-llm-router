"""pytest config: enable asyncio mode if pytest-asyncio is installed."""
import pytest

pytest_plugins = ()

# pytest-asyncio: auto mode for all async test functions
def pytest_configure(config):
    try:
        import pytest_asyncio  # noqa
        config.option.asyncio_mode = "auto"
    except ImportError:
        pass
