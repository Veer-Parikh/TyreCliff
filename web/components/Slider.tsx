"use client";

import type { CSSProperties } from "react";

interface SliderProps {
  id: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  format?: (value: number) => string;
  onChange: (value: number) => void;
}

/** Range input with a live value readout and an accent fill up to the thumb. */
export function Slider({ id, label, value, min, max, step, format, onChange }: SliderProps) {
  const fill = `${((value - min) / (max - min)) * 100}%`;
  return (
    <div className="control slider">
      <label htmlFor={id}>
        {label}: <span className="slider-value">{format ? format(value) : value}</span>
      </label>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ "--fill": fill } as CSSProperties}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </div>
  );
}