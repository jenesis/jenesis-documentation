# The planner reports a break in a resource's occupancy that is not there

Module: `planner`.

## Observed

Times are counted in minutes of a day. A room is booked from 10:00 to 11:00 (minutes 600 to 660), and after that
from 09:00 to 10:00 (minutes 540 to 600). Asked for the occupied blocks of the room over the day, the planner
answers two blocks, 540 to 600 and 600 to 660. Asked whether the room is occupied throughout 09:00 to 11:00, or
throughout 09:50 to 10:10, it answers no. Asked for the longest occupied block, it answers a block of one hour.

When the same two bookings are made in the other order, the earlier one first, the planner answers one block from
540 to 660, yes to both questions, and a longest block of two hours.

The same shows where a booking fills the gap between two others exactly: 09:00 to 10:00 and 11:00 to 12:00 are
booked, and then 10:00 to 11:00. The planner reports two blocks, 540 to 660 and 660 to 720, although the room is
in use for three hours without a break.

The planner also answers for several resources together, with the blocks in which at least one of them is in use.
The room is booked from 09:00 to 10:00 and the hall from 10:00 to 11:00. For the two together the planner answers
two blocks, 540 to 600 and 600 to 660, where one block from 540 to 660 is expected.

## Expected

The blocks of uninterrupted use do not depend on the order in which the bookings were made. Bookings that follow
one another without a gap form one block, whichever was made first and whether they are of one resource or of
several that are asked for together, and every answer that is derived from the blocks - whether a resource is
occupied throughout an interval, its longest occupied block, the number of blocks - agrees with that.
