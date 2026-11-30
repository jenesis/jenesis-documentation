# The planner offers a slot in which a resource is still taken

Module: `planner`.

## Observed

Times are counted in minutes of a day. A room is booked from 08:00 to 09:30 (minutes 480 to 570). Asked for the
earliest slot of 30 minutes for the room between 09:00 and 12:00 (minutes 540 to 720), the planner answers 540 to
570, the last half hour of the booking. Asked to reserve that slot for the room and a person, it books the person
and then fails with a conflict for the room.

Asked for the same slot between 08:00 and 12:00, the planner answers 570 to 600, and reserving it works.

It is the same with several resources. The room is booked from 08:20 to 09:20 and the hall from 08:40 to 09:50;
for the two together, a slot of 10 minutes between 09:00 and 11:40 is answered as 540 to 550, when both are taken.

A window that lies inside one long booking, 09:00 to 11:00 inside a booking from 08:00 to 12:00, is answered with
a slot at 09:00, where no slot is expected at all.

## Expected

A slot never overlaps a booking of a resource it is requested for, wherever the window begins. A booking that is
running when the window opens takes the time up to its end like any other booking, the answer for a window agrees
with the answer for a longer window that holds it, and reserving the earliest slot does not fail.
