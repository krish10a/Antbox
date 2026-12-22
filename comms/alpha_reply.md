Subject: Re: Interview pipeline - root causes found and immediate fixes live

Hi Dana,

Thank you for flagging this directly—you were right, and we owe your team a clear accounting.

Two separate issues hit ALPHA since late October:

1. **Scheduling & notice times (fixed today):** On October 26, an automated configuration sync accidentally changed ALPHA's timezone from Pacific Time (`America/Los_Angeles`) to India time (`Asia/Kolkata`). That caused 24 of your 42 completed-window roles to receive out-of-hours interview slots (59 slots total) and sent 65 partner notices at night Pacific Time. We have restored `America/Los_Angeles` today, so new bookings and notices return to your business hours immediately.

2. **Already-placed candidates (fix in progress):** After a November 2 event-schema update, our matching filter stopped recognizing newly placed interns, allowing 15 active interns across 22 scheduled interviews (14 ALPHA roles) to appear available. Our engineering team is deploying a permanent patch to block active placements before any slot is booked, targeting completion within 48 hours. Until then, we are manually auditing every ALPHA shortlist before sending it to your team.

Restoring both fixes brings your pipeline back above our 90% on-time target (based on our audit of November roles, which were 24/42 met and would have been 38/42 met).

I will send you a verified status update on Monday with confirmation of the permanent placement filter deployment and your clean slate of next week's candidates.

Best,
AntBox Deployment Desk
