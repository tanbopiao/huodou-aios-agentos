"""算子 27 · 关键帧 9:16 一致性（PARKED-NONBLOCKING）。

图像 / 视频生成管线与素材库授权未就位；本地只比对文本描述符（比例、外观、
配色、风格），不调用生成管线；图像级一致性质检保持占位边界。
"""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.base import Operator, OperatorResult
from ...core.context import Context
from .._helpers import get_input, make_parked_result

_EXPECTED_RATIO = "9:16"
_COMPARE_DIMENSIONS = ("appearance", "palette", "style")


class Op27Keyframe9x16Consistency(Operator):
    operator_id = 27

    def run(self, context: Context) -> OperatorResult:
        keyframes: List[Dict[str, Any]] = get_input(context, "keyframes", [])

        drift_items: List[Dict[str, Any]] = []
        reference: Dict[str, Any] = keyframes[0] if keyframes else {}

        for frame in keyframes:
            frame_id = str(frame.get("frame_id", ""))
            if str(frame.get("ratio", "")) != _EXPECTED_RATIO:
                drift_items.append(
                    {
                        "frame_id": frame_id,
                        "dimension": "appearance",
                        "detail": f"比例 {frame.get('ratio')} 不符合 {_EXPECTED_RATIO}",
                    }
                )
            for dimension in _COMPARE_DIMENSIONS:
                ref_value = reference.get(dimension)
                value = frame.get(dimension)
                if ref_value and value and str(value) != str(ref_value):
                    drift_items.append(
                        {
                            "frame_id": frame_id,
                            "dimension": dimension,
                            "detail": f"{dimension} 描述符与首帧不一致",
                        }
                    )

        consistency_ok = not drift_items

        result = make_parked_result(self, context)
        result.outputs["consistency_ok"] = consistency_ok
        result.outputs["drift_items"] = drift_items
        result.extra["image_pipeline_parked"] = True
        return result
