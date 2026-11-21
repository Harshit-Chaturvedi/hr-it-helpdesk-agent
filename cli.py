"""Command Line Interface (CLI) for the Helpdesk AI Agent."""

from __future__ import annotations

import argparse
import sys

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.contracts import UserRole

console = Console()


def print_banner(user: str, role: str) -> None:
    """Display interactive CLI header banner."""
    content = (
        f"[bold cyan]HR/IT Enterprise Helpdesk AI Agent[/bold cyan]\n"
        f"Active Session: [bold green]{user}[/bold green] | "
        f"Role: [bold yellow]{role}[/bold yellow]\n"
        f"Type [bold white]'exit'[/bold white] or [bold white]'quit'[/bold white] to leave.\n"
        f"Special commands: [bold white]/whoami[/bold white], "
        f"[bold white]/switch <user> <role>[/bold white]"
    )
    console.print(Panel(content, border_style="cyan"))


def run_interactive(agent: HelpdeskAgent, initial_user: str, initial_role: UserRole) -> None:
    """Run interactive chat session with session user & role switching support."""
    current_user = initial_user
    current_role = initial_role

    print_banner(current_user, current_role.value)

    while True:
        try:
            prompt_label = f"[{current_user} ({current_role.value})] > "
            user_input = console.input(f"[bold green]{prompt_label}[/bold green]").strip()

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit"):
                console.print("[dim]Goodbye![/dim]")
                break

            if user_input.lower() == "/whoami":
                console.print(
                    f"[cyan]Current user:[/cyan] {current_user} | "
                    f"[cyan]Role:[/cyan] {current_role.value}"
                )
                continue

            if user_input.startswith("/switch"):
                parts = user_input.split()
                if len(parts) >= 3:
                    new_user = parts[1].upper()
                    new_role_str = parts[2].lower()
                    try:
                        current_role = UserRole(new_role_str)
                        current_user = new_user
                        console.print(
                            f"[green]Switched active session to {current_user} "
                            f"({current_role.value})[/green]"
                        )
                    except ValueError:
                        console.print(
                            f"[red]Invalid role: {new_role_str}. "
                            f"Options: employee, hr, it_admin[/red]"
                        )
                else:
                    console.print(
                        "[yellow]Usage: /switch <employee_id> <employee|hr|it_admin>[/yellow]"
                    )
                continue

            with console.status("[bold cyan]Processing query...[/bold cyan]", spinner="dots"):
                response = agent.ask(user_input, employee_id=current_user, role=current_role)

            console.print()
            console.print(
                Panel(
                    Markdown(response),
                    title="[bold cyan]Agent Response[/bold cyan]",
                    border_style="blue",
                )
            )
            console.print()

        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Session ended by user.[/dim]")
            break
        except Exception as exc:
            console.print(f"[bold red]Error:[/bold red] {exc}")


def main() -> None:
    """CLI Entrypoint parsing arguments and dispatching to interactive or single query."""
    parser = argparse.ArgumentParser(
        description="HR/IT Helpdesk AI Agent CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--user",
        type=str,
        default="E102",
        help="Session employee ID (e.g., E101, E102)",
    )
    parser.add_argument(
        "--role",
        type=str,
        default="employee",
        choices=["employee", "hr", "it_admin"],
        help="Session user authorization role",
    )
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Single query to execute in non-interactive batch mode",
    )

    args = parser.parse_args()
    role = UserRole(args.role)
    user = args.user.upper()

    agent = HelpdeskAgent()

    if args.query:
        # Non-interactive mode
        response = agent.ask(args.query, employee_id=user, role=role)
        console.print(Markdown(response))
        sys.exit(0)
    else:
        # Interactive chat mode
        run_interactive(agent, initial_user=user, initial_role=role)


if __name__ == "__main__":
    main()
