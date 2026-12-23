from pathlib import Path
import struct
def props(f):
 a=f.read_bytes();b=f.with_suffix('.uexp').read_bytes()
 # cooked name map
 i=24+20*struct.unpack_from('<i',a,20)[0];i+=4
 i+=4+struct.unpack_from('<i',a,i)[0]+4
 count,j=struct.unpack_from('<ii',a,i);names=[]
 for _ in range(count):
  n=struct.unpack_from('<i',a,j)[0];j+=4;length=n if n>=0 else -2*n
  names.append(a[j:j+length].decode('utf8' if n>=0 else 'utf16',errors='replace').strip('\0'));j+=length+4
 for typ,fmt in [('FloatProperty','f'),('IntProperty','i')]:
  if typ not in names:continue
  pat=struct.pack('<iiiib',names.index(typ),0,4,0,0);i=b.find(pat)
  while i>=0:
   idx=struct.unpack_from('<i',b,i-8)[0]
   if 0<=idx<len(names):yield names[idx],i+17,fmt,struct.unpack_from('<'+fmt,b,i+17)[0]
   i=b.find(pat,i+1)
