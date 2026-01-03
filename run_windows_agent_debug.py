import sys
import traceback
sys.path.insert(0, 'e:\\navy\\navy\\unified-ipsec-solution')

from agents.windows.src.main import main

try:
    main()
except Exception as e:
    print(f"\n\nFATAL ERROR:\n{traceback.format_exc()}", flush=True)
    sys.exit(1)
