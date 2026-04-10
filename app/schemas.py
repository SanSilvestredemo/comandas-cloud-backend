from pydantic import BaseModel, Field


class TouchItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    obs: str | None = None


class GeneralObsIn(BaseModel):
    obs: str = Field(default='', max_length=250)


class UpdateObsIn(BaseModel):
    obs: str = Field(default='', max_length=250)


class EnviarMesaIn(BaseModel):
    mozo_name: str = Field(min_length=1, max_length=80)


class CobrarMesaIn(BaseModel):
    caja_name: str = Field(min_length=1, max_length=80)


class MenuConfigIn(BaseModel):
    menu_price: float = Field(gt=0)
    entrada_price: float = Field(gt=0)
    segundo_price: float = Field(gt=0)
    hora_limite: str = Field(min_length=4, max_length=10)
    entradas: list[str] = Field(default_factory=list)
    segundos: list[str] = Field(default_factory=list)
