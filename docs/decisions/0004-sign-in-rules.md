# 4. Sign-in rules

## Context

Night staff share computers. The requirements ask for a password, a code from an authenticator app, and signing out after 10 minutes without activity on shared computers.

## Choice

- **Two steps for everyone.** After a first password sign-in, only the phone set-up opens. It must be done within 30 minutes of signing in, so nobody can add their own phone on a computer left open. django-allauth does not enforce this, so `StaffView` and `JustSignedIn` do.
- **A computer is shared unless the person says otherwise.** If that message is lost, the short limit stays.
- **Only a person counts as activity.** Requests that a page makes by itself must send `X-Background`. The page also clears itself after 10 minutes, and tells the server about typing and scrolling at most once a minute.
- **12 hours at most** on any computer, about one long shift.
- **Real time, even when the demo clock is frozen.** A frozen clock would keep sessions open for ever. `clock.real_now()` is only for this.
- **Few addresses.** Only the five django-allauth addresses that the pages use are open. Public sign-up, password reset and "remember this device" do not exist.
- **The authenticator key and recovery codes are encrypted** with `TWO_STEP_KEY`. Recovery codes are shown once.
- **Demo sign-in skips the code,** works only for the invented staff and ends when demo mode is switched off.

## Consequences

- Someone who loses the phone and the recovery codes cannot get in. An administrator needs a way to reset this, in step 11.
- Losing `TWO_STEP_KEY` means everyone sets up again.
- Every later feature that asks for news in the background must send `X-Background`.
