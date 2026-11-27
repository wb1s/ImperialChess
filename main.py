import tkinter as tk

from gui import ImperialChessApp


def main() -> None:
    root = tk.Tk()
    ImperialChessApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
