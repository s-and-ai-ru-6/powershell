Class BowlingGame {
    [System.Collections.Generic.List[int]] hidden $_rolls
    [int] hidden $_frame
    [int] hidden $_rollInFrame
    [int] hidden $_framePins
    [int] hidden $_tenthFirstBonus
    [bool] hidden $_tenthNeedsBonus
    [int] hidden $_tenthBonusCount

    BowlingGame() {
        $this._rolls = [System.Collections.Generic.List[int]]::new()
        $this._frame = 1
        $this._rollInFrame = 0
        $this._framePins = 0
        $this._tenthFirstBonus = -1
        $this._tenthNeedsBonus = $false
        $this._tenthBonusCount = 0
    }

    [bool] hidden IsGameComplete() {
        if ($this._frame -le 10) { return $false }
        if (-not $this._tenthNeedsBonus) { return $true }
        return $this._tenthBonusCount -eq 0
    }

    [void] Roll([int]$pins) {
        if ($pins -lt 0 -or $pins -gt 10) { throw "Invalid pin count" }
        if ($this.IsGameComplete()) { throw "Game is already complete" }

        if ($this._frame -lt 10) {
            if ($this._rollInFrame -eq 0) {
                if ($pins -eq 10) {
                    $this._frame++
                } else {
                    $this._rollInFrame = 1
                    $this._framePins = $pins
                }
            } else {
                if ($this._framePins + $pins -gt 10) { throw "Frame total exceeds 10" }
                $this._frame++
                $this._rollInFrame = 0
                $this._framePins = 0
            }
        } elseif ($this._frame -eq 10) {
            if ($this._rollInFrame -eq 0) {
                if ($pins -eq 10) {
                    $this._tenthNeedsBonus = $true
                    $this._tenthBonusCount = 2
                    $this._frame++
                } else {
                    $this._rollInFrame = 1
                    $this._framePins = $pins
                }
            } else {
                if ($this._framePins + $pins -gt 10) { throw "Frame total exceeds 10" }
                if ($this._framePins + $pins -eq 10) {
                    $this._tenthNeedsBonus = $true
                    $this._tenthBonusCount = 1
                }
                $this._frame++
                $this._rollInFrame = 0
                $this._framePins = 0
            }
        } else {
            # 10th-frame bonus rolls
            if ($this._tenthBonusCount -eq 2 -and $this._tenthFirstBonus -eq -1) {
                $this._tenthFirstBonus = $pins
            } elseif ($this._tenthBonusCount -eq 1 -and $this._tenthFirstBonus -ge 0 -and $this._tenthFirstBonus -lt 10) {
                if ($this._tenthFirstBonus + $pins -gt 10) { throw "Bonus rolls exceed 10" }
            }
            $this._tenthBonusCount--
        }

        $this._rolls.Add($pins)
    }

    [int] Score() {
        if ($this._rolls.Count -eq 0) { throw "Game has not started" }
        if (-not $this.IsGameComplete()) { throw "Game is incomplete" }

        $total = 0
        $i = 0
        for ($frame = 1; $frame -le 10; $frame++) {
            if ($this._rolls[$i] -eq 10) {
                $total += 10 + $this._rolls[$i + 1] + $this._rolls[$i + 2]
                $i += 1
            } elseif ($this._rolls[$i] + $this._rolls[$i + 1] -eq 10) {
                $total += 10 + $this._rolls[$i + 2]
                $i += 2
            } else {
                $total += $this._rolls[$i] + $this._rolls[$i + 1]
                $i += 2
            }
        }
        return $total
    }
}
