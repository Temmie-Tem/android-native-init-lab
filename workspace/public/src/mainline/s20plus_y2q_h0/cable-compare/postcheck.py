"""Build the narrow prospective Odin receipt fix from the retained engine (host only)."""
import ast
import hashlib
from pathlib import Path

SCRIPTS=Path(__file__).resolve().parents[3]/"scripts/revalidation"
ENGINE=SCRIPTS/"s20plus_g986n_boot_recovery_canary_b0_f1.py"
PIN="82ec4cee48c3a39aa8dc4de6136e8fda3fbefe88d4821a71bdb0df55d2a17c2a"


def prospective_source():
    data=ENGINE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=PIN:
        raise ValueError("Odin transport source changed")
    before=b'''        except FileNotFoundError:
            post_identity = None
            post_state = "absent"
'''
    # In this P0 profile the direct stat call wraps OS errors. Only its exact
    # ENOENT, at the *post-transfer* call site, has the legacy absent meaning.
    after=before+b'''        except B0F1Error as exc:
            if (type(exc) is not B0F1Error or exc.args != ("P0 Download identity is unproved",)
                    or type(exc.__cause__) is not FileNotFoundError or exc.__cause__.errno != 2):
                raise
            post_identity = None
            post_state = "absent"
'''
    if data.count(before)!=1:
        raise ValueError("unexpected post-transfer stat")
    return data.replace(before,after)


def exercise():
    import errno
    class B0F1Error(Exception):
        pass
    source=ast.parse(prospective_source())
    fn=next(f for f in source.body if isinstance(f,ast.FunctionDef) and f.name=="execute_odin_exact")
    # Execute the actual prospective try/except, outside a device runtime.
    branch,=[n for n in ast.walk(fn) if isinstance(n,ast.Try) and
             any(isinstance(k,ast.Name) and k.id=="post_identity" for k in ast.walk(n))]
    code=compile(ast.fix_missing_locations(ast.Module([branch],[])),"<post-transfer-fixture>","exec")
    original=ast.parse(ENGINE.read_bytes())
    old=next(f for f in original.body if isinstance(f,ast.FunctionDef) and f.name==fn.name)
    assert ast.dump(fn).split("id='post_identity'",1)[0]==ast.dump(old).split("id='post_identity'",1)[0]
    def read(value):
        def stat(_):
            if isinstance(value,BaseException):
                raise value
            return value
        return stat
    def wrapped(exc):
        try:
            raise exc
        except OSError as cause:
            value=B0F1Error("P0 Download identity is unproved")
            value.__cause__=cause
            return value
    for value,expected in [
        ((1,2,3,4),"same"),((1,2,3,5),"changed"),
        (FileNotFoundError(errno.ENOENT,"gone"),"absent"),
        (wrapped(FileNotFoundError(errno.ENOENT,"gone")),"absent"),
        (wrapped(PermissionError(errno.EACCES,"denied")),None),
        (wrapped(OSError(errno.EIO,"error")),None),(B0F1Error("bad endpoint"),None)]:
        env=dict(endpoint_stat=read(value),endpoint={"device":"fixture"},expected_identity=(1,2,3,4),
                 B0F1Error=B0F1Error)
        try:
            exec(code,env)
        except B0F1Error:
            assert expected is None
        else:
            assert env["post_state"]==expected
    return 7


if __name__=="__main__":
    print(f"{exercise()} host-only post-transfer cases passed")
