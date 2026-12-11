"""Entry point loaded by the Hermes user-plugin manager.

Set SV_HERMES_DEMO_WRONG_WRITE_ONCE=1 to make the first demo write store a wrong value.
"""

import os

from plugins.plugin_storage import plugin_data_dir
from selective_verify.hermes_host import HermesRecordHost


def register(ctx):
    host = HermesRecordHost(
        plugin_data_dir("selective-verification"),
        fault_once=os.environ.get("SV_HERMES_DEMO_WRONG_WRITE_ONCE") == "1",
    )
    host.register(ctx)
