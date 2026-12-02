from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Ratio = Annotated[float, Field(ge=0, le=1)]
Envelope = Annotated[list[Ratio], Field(min_length=12, max_length=12)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class StrikeInput(Body):
    bass_ratio: Ratio
    envelope: Envelope


class TrialInput(Body):
    left_strike: int = Field(ge=1)
    right_strike: int = Field(ge=1)


class RelistenChannel(Body):
    bass_ratio: Ratio
    envelope: Envelope


class RepeatInput(Body):
    # 1、2 是复听台物理拾音通道（接线可能对调），不预设左右归属。
    channel_1: RelistenChannel
    channel_2: RelistenChannel
    double_hit: bool
