from .chat import COMMAND as CHAT_COMMAND
from .doctor import COMMAND as DOCTOR_COMMAND
from .new import COMMAND as NEW_COMMAND
from .registry import Command
from .run import COMMAND as RUN_COMMAND

COMMANDS = (
    CHAT_COMMAND,
    NEW_COMMAND,
    RUN_COMMAND,
    DOCTOR_COMMAND,
)

__all__ = ["COMMANDS", "Command"]
