Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Users\user\cs2_team_site"
sh.Run """C:\Users\user\AppData\Local\Python\pythoncore-3.15-64\python.exe"" ""C:\Users\user\cs2_team_site\app.py"" sync-all", 0, False
