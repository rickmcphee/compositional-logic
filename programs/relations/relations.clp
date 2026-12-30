% Building new relations out of old ones, using a small family and a course.

parent ann bob
parent ann cat
parent bob dan
parent cat eve

grandparent == parent . parent
child == ~parent
ancestor == parent+

distinct == neg id
sibling == parent . ~parent && distinct

% Relational division: who has passed every required module?
required logic
required algebra
student kim
student lee
passed kim logic
passed kim algebra
passed lee logic

missing S if required M, not (passed S M)
graduate S if student S, not (missing S)
