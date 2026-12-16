from dataclasses import dataclass
from math import isfinite
@dataclass(frozen=True)
class Risk:
    capital: float = 177000
    def quantity(self, entry, stop, lot, pnl=0, trades=0):
        if not all(isfinite(x) for x in (entry,stop,pnl)) or not isinstance(lot,int) or lot<=0 or not 0<stop<entry or trades>=1 or pnl<=-self.capital*.005: return 0
        budget=min(self.capital*.0025,self.capital*.005+min(pnl,0))
        return max(0,min(int((budget-40)//((entry-stop+(entry+stop)*.001)*lot)),int(self.capital//(entry*lot)))*lot)
