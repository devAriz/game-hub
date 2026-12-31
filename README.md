# Game Hub

**[Download GameHub.exe for Windows](https://github.com/devAriz/game-hub/releases/latest/download/GameHub.exe)**

Six classic tabletop games in one sharp full-screen app: Tic Tac Toe, Draughts, Chess, Rock Paper Scissors, Connect Four, and Snakes and Ladders. Play with a friend on one computer or against the computer. Written in Python with pygame.

No installation is needed. Your settings are saved in `settings.json` beside the exe.

The exe is not signed, so Windows Smart App Control may block it. If it does, run the game from source (see below).

## How to play

1. Pick a game in the lobby.
2. Choose **2 Players** or **vs AI**. Tic Tac Toe, Draughts, Chess and Connect Four also offer Easy and Hard.
3. Play with the mouse or the keyboard. Every game shows its rules beside the board.

| Key | Action |
|---|---|
| Arrows, Enter | Move the cursor, select |
| Tab | Switch between the board and the buttons |
| R | Restart the round |
| M | Sound on or off |
| Esc | Back; press twice in the lobby to close |
| F11 | Full screen or window |

In 2-player Rock Paper Scissors, Player 1 uses A / S / D and Player 2 uses J / K / L.

## Run from source

You need Python 3.12.

```powershell
git clone https://github.com/devAriz/game-hub.git
cd game-hub
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Run the tests with `.venv\Scripts\python -m unittest discover -s tests -t .`

## Build the exe

```powershell
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\python -m PyInstaller --onefile --windowed --name GameHub --icon gamehub.ico --add-data "gamehub.ico;." --hidden-import tictactoe --hidden-import draughts --hidden-import chess_game --hidden-import rps --hidden-import connect_four --hidden-import snakes_ladders main.py
```
