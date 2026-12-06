from dataclasses import dataclass, field


@dataclass
class Decimal32:
    binary: str
    hexadecimal: str
    sign: str
    combination: str
    exponent_continuation: str
    coefficient_continuation: str


# result container 
@dataclass
class Decimal32Result:
    kind: str                    # "finite" | "zero" | "inf" | "qnan" | "snan"
    sign: int                    
    coefficient: int = 0         
    exponent: int = 0            
    digits: str = ""             # 7-digit coefficient string
    binary: str = ""             # 32-bit string, grouped  s | comb | expc | coef
    hex: str = ""                
    decimal: str = ""            
    scientific: str = ""        
    steps: list[str] = field(default_factory=list)  # for the UI / video
