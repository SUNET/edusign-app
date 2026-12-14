import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { useEffect, useRef } from "react";
import { poll, setPolling, setTimerId } from "slices/Poll";

type TimerId = ReturnType<typeof setTimeout>;

export default function Poll() {
  const shouldPoll = useAppSelector((state) => state.poll.poll);
  const disabled = useAppSelector((state) => state.poll.disablePoll);
  const dispatch = useAppDispatch();
  const timerRef = useRef<TimerId | null>(null);

  useEffect(() => {
    if (disabled || !shouldPoll) return;

    dispatch(setPolling(false));
    const timerId = setTimeout(() => {
      void dispatch(poll());
    }, 15000);
    timerRef.current = timerId;
    dispatch(setTimerId(timerId));
  }, [disabled, shouldPoll, dispatch]);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) clearTimeout(timerRef.current);
    };
  }, []);

  return null;
}
