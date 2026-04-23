import os
import sys

print("Current directory:", os.getcwd())
print("\nFiles in current directory:")
for item in os.listdir('.'):
    print(f"  - {item}")

print("\nPython path:")
for path in sys.path:
    print(f"  - {path}")

print("\nChecking required files:")
required_files = ['app.py', 'video_processor.py', 'requirements.txt']
for file in required_files:
    exists = "✓" if os.path.exists(file) else "✗"
    print(f"  {exists} {file}")