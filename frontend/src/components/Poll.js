import { useAppDispatch, useAppSelector } from "init-app/hooks";
import { useEffect, useRef } from "react";
import { poll, setPolling, setTimerId } from "slices/Poll";

const POLL_INTERVAL_MS = 15000;

export default function Poll() {
  const shouldPoll = useAppSelector((state) => state.poll.poll);
  const disabled = useAppSelector((state) => state.poll.disablePoll);
  const dispatch = useAppDispatch();
  const timerRef = useRef(null);

  useEffect(() => {
    if (disabled || !shouldPoll) return;

    dispatch(setPolling(false));
    timerRef.current = setTimeout(() => {
      void dispatch(poll());
    }, POLL_INTERVAL_MS);
    dispatch(setTimerId(timerRef.current));
  }, [disabled, shouldPoll, dispatch]);

  useEffect(() => {
    return () => clearTimeout(timerRef.current);
  }, []);

  return null;
}
