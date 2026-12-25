#!/usr/bin/env python3
import sys, os
sys.path.insert(0, "src")
from utils.piarc_format import write_piarc_v3, read_piarc_v3
blocks = [{'start_pos':100,'end_pos':104},
          {'start_pos':104,'end_pos':108},
          {'start_pos':108,'end_pos':112},
          {'start_pos':9999,'end_pos':100003},
          {'backup_data':b'hi', 'orig_size':2}]
files = [{'name':'t.bin','orig_size':10,'xor_key':0x3F,'blocks':blocks}]
write_piarc_v3('/tmp/run.piarc', files, flags=1, pi_precision=1000000)
r = read_piarc_v3('/tmp/run.piarc')
for b in r['files'][0]['blocks']:
    print(b)
print(f"size: {os.path.getsize('/tmp/run.piarc')} bytes")
