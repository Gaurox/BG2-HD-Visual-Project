import hashlib
import json
import sys
import time
from pathlib import Path

import onnx
import tensorrt as trt


ROOT=Path(".work/character-rife-6110-complet-20261214-v1")
SOURCE=Path("G:/FrameShiftModels/rife/rife_v426_x2.onnx")
FIELDS=("/ifnet/Concat_41_output_0","/ifnet/Concat_42_output_0","/ifnet/Sigmoid_output_0")
LOGGER=trt.Logger(trt.Logger.WARNING)


def build(d):
    out=ROOT/f"motion-{d}.engine"
    if out.exists():
        return
    start=time.perf_counter()
    raw=SOURCE.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="51dde376c8bd71baab7ffab7e436188b5493f8e5e0308b6b05b0f3c700ae2737"
    graph=onnx.load_from_string(raw)
    for k,dims in zip(FIELDS,[(1,d,d,2),(1,d,d,2),(1,1,d,d)],strict=True):
        graph.graph.output.append(onnx.helper.make_tensor_value_info(k,onnx.TensorProto.FLOAT,dims))
    builder=trt.Builder(LOGGER)
    net=builder.create_network()
    parser=trt.OnnxParser(net,LOGGER)
    if not parser.parse(graph.SerializeToString()):
        raise RuntimeError([str(parser.get_error(i)) for i in range(parser.num_errors)])
    config=builder.create_builder_config()
    config.set_flag(trt.BuilderFlag.FP16)
    config.builder_optimization_level=2
    config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE,2**31)
    p=builder.create_optimization_profile()
    for n in ("img0","img1"):
        p.set_shape(n,*((1,3,d,d),)*3)
    config.add_optimization_profile(p)
    engine=builder.build_serialized_network(net,config)
    assert engine is not None
    out.write_bytes(bytes(engine))
    info=dict(width=d,height=d,seconds=round(time.perf_counter()-start,3),tensorrt=trt.__version__)
    (ROOT/f"motion-{d}.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(info),flush=True)


if __name__=="__main__":
    for d in map(int,sys.argv[1:]):
        build(d)
