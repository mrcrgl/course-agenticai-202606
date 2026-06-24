from __future__ import annotations

from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from typing import Callable, Protocol


class CommandHandler(Protocol):
    def __call__(self, args: Namespace) -> int: ...


@dataclass(frozen=True, slots=True)
class Command:
    name: str
    help: str
    configure: Callable[[ArgumentParser], None]
    handler: CommandHandler

    def register(self, subparsers: _SubParsersAction[ArgumentParser]) -> None:
        parser = subparsers.add_parser(self.name, help=self.help, description=self.help)
        self.configure(parser)
        parser.set_defaults(handler=self.handler)
