"""Launch Label Studio with on-demand stack diagnostics on Linux/Colab."""
import faulthandler,runpy,signal,sys
faulthandler.enable()
if hasattr(signal,'SIGUSR1'):
    faulthandler.register(signal.SIGUSR1,all_threads=True)
sys.argv=['label-studio']+sys.argv[1:]
runpy.run_module('label_studio.server',run_name='__main__')
