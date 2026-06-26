from .chat import COMMAND as CHAT_COMMAND
from .compare import COMMAND as COMPARE_COMMAND
from .doctor import COMMAND as DOCTOR_COMMAND
from .job_runtime import COMMAND as JOB_RUNTIME_COMMAND
from .mcp_server import COMMAND as MCP_SERVER_COMMAND
from .new import COMMAND as NEW_COMMAND
from .registry import Command
from .run import COMMAND as RUN_COMMAND
from .scorecards import COMMAND as SCORECARDS_COMMAND

COMMANDS = (
    CHAT_COMMAND,
    COMPARE_COMMAND,
    NEW_COMMAND,
    RUN_COMMAND,
    JOB_RUNTIME_COMMAND,
    DOCTOR_COMMAND,
    MCP_SERVER_COMMAND,
    SCORECARDS_COMMAND,
)

__all__ = ["COMMANDS", "Command"]
