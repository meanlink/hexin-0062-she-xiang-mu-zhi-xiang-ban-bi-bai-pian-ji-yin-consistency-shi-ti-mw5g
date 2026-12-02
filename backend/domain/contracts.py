from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Ratio = Annotated[float, Field(ge=0, le=1)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class StrikeInput(Body):
    bass_ratio: Ratio
    envelope: list[Ratio] = Field(min_length=12, max_length=12)


class TrialInput(Body):
    left_strike: int = Field(ge=1)
    right_strike: int = Field(ge=1)


class RepeatInput(Body):
    left_bass: Ratio
    right_bass: Ratio
    double_hit: bool
