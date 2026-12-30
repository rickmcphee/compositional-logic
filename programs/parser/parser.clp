% Combinator parsing (thesis, section 1.1).  A parser is a relation between
% the input text, the value read from it, and the text left over:
%     P Input Value Rest
% Because parsers are relations, some also run backwards as printers.


%%%% Primitive parsers %%%%

succeed V X V X
satisfy P (C:X) C X if P C
literal C (C:X) C X


%%%% Combinators.  P || Q, from the prelude, reads either P or Q. %%%%

(P $then Q) X (V,W) Y if P X V Z, Q Z W Y
(P $using F) X V Y if P X W Y, F W = V
P $xthen Q == P $then Q $using outr             % keep the right value
P $thenx Q == P $then Q $using outl             % keep the left value
many P == some P || succeed []                  % zero or more
some P == P $then (many P) $using cons          % one or more


%%%% A calculator:  expr ::= term (+|-) term | term
%%%%                term ::= factor (*|/) factor | factor
%%%%                factor ::= digits | ( expr )

digit D if member D "0123456789"

tonum X = num X
toadd (X,Y) = add X Y
tosub (X,Y) = sub X Y
tomul (X,Y) = mul X Y
todiv (X,Y) = div X Y

expr == term $then ((literal '+') $xthen term) $using toadd
     || term $then ((literal '-') $xthen term) $using tosub
     || term

term == factor $then ((literal '*') $xthen factor) $using tomul
     || factor $then ((literal '/') $xthen factor) $using todiv
     || factor

factor == (some (satisfy digit)) $using tonum
       || (literal '(') $xthen (expr $thenx (literal ')'))
