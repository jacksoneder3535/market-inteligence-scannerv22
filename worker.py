import os,time
from documents import scan
if __name__=='__main__':
 while True:
  try: print('New documents:',scan(os.getenv('SEC_EMAIL','')),flush=True)
  except Exception as e: print('Scan failed:',e,flush=True)
  time.sleep(300)
