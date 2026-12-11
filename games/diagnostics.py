"""Keep recoverable Python errors and native fault traces on the local machine."""
from pathlib import Path
import faulthandler,sys,traceback
from datetime import datetime

_stream=None

def log_path():
    if sys.platform=='darwin':
        return Path.home()/'Library'/'Logs'/'MH Vienna Trainer'/'diagnostics.log'
    return Path.home()/'MH Vienna Trainer'/'logs'/'diagnostics.log'

def install():
    global _stream
    try:
        path=log_path();path.parent.mkdir(parents=True,exist_ok=True)
        _stream=path.open('a',encoding='utf-8',buffering=1)
        _stream.write(f'\n--- App start {datetime.now().isoformat()} ({sys.platform}) ---\n')
        faulthandler.enable(_stream,all_threads=True)
        def hook(kind,error,tb):
            traceback.print_exception(kind,error,tb,file=_stream)
            _stream.flush()
            sys.__excepthook__(kind,error,tb)
        sys.excepthook=hook
    except OSError:
        pass

def record_error():
    if _stream:
        traceback.print_exc(file=_stream)
        _stream.flush()
