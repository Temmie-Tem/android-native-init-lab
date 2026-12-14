"""S12-v2 bounded framing. The terminal record is diagnostic, never authority."""
import hashlib
import struct

if __package__:
    from . import plan
else:
    import plan

PAGE=b"S12PAGE2"
DONE=b"S12DONE2"
SAVED=b"S12SAVED"
STEP=b"S12STEP2"
CONT=b"S12CONT2"
STOP=b"S12STOP2"
PERF=b"S12PERF2"
HEADER=struct.Struct(">IIH")
BLOCK=40+HEADER.size+32
TOTAL=plan.TRACE+plan.PAGES*BLOCK+76


def require(value, text):
    if not value:
        raise ValueError(text)


def u32(n):
    if type(n) is not int or not 0<=n<2**32:
        raise ValueError("Invalid counter")
    return n.to_bytes(4,"big")


def read_frame(read, ctx, count):
    require(len(ctx)==32 and 1<count<plan.MAX_STEPS,"terminal binding")
    chain=hashlib.sha256(PAGE+ctx).digest()
    body=bytearray()
    for index in range(plan.PAGES):
        size=min(plan.PAGE,plan.TRACE-len(body))
        header=HEADER.pack(count,index,size)
        require(read(BLOCK)==PAGE+ctx+header+chain,"wrong page, boot context or order")
        data=read(size)
        require(len(data)==size,"short payload")
        body.extend(data)
        chain=hashlib.sha256(chain+header+data).digest()
    receipt=ctx+u32(count)+chain
    require(len(body)==plan.TRACE and read(76)==DONE+receipt,"missing final digest")
    return bytes(body),SAVED+receipt


def replay(stream,ctx,count):
    require(len(stream)==TOTAL,"truncated or extra page data")
    import io
    return read_frame(io.BytesIO(stream).read,ctx,count)[0]
