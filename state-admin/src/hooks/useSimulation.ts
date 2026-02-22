import { useState, useEffect, useRef, useCallback } from "react";

interface SimulationState {
  isPlaying: boolean;
  dayOffset: number;
  currentDate: Date;
  speed: number;
}

const START_DATE = new Date(2026, 1, 1); // Feb 1, 2026

export function useSimulation() {
  const [state, setState] = useState<SimulationState>({
    isPlaying: false,
    dayOffset: 0,
    currentDate: new Date(START_DATE),
    speed: 1000, // 1 day = 1 second
  });
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const play = useCallback(() => setState(s => ({ ...s, isPlaying: true })), []);
  const pause = useCallback(() => setState(s => ({ ...s, isPlaying: false })), []);
  const reset = useCallback(() => {
    setState({ isPlaying: false, dayOffset: 0, currentDate: new Date(START_DATE), speed: 1000 });
  }, []);

  useEffect(() => {
    if (state.isPlaying) {
      intervalRef.current = setInterval(() => {
        setState(s => {
          const newOffset = s.dayOffset + 1;
          const newDate = new Date(START_DATE);
          newDate.setDate(newDate.getDate() + newOffset);
          return { ...s, dayOffset: newOffset, currentDate: newDate };
        });
      }, state.speed);
    } else if (intervalRef.current) {
      clearInterval(intervalRef.current);
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [state.isPlaying, state.speed]);

  return { ...state, play, pause, reset };
}
