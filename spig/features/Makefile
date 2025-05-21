OBJS 	= features.o 
CC 	= g++
DEBUG 	= -g

CFLAGS 	= -Wall -Wno-deprecated -DNDEBUG $(DEBUG)
LFLAGS 	= -Wall $(DEBUG)
NAME 	= my_features

$(NAME) : $(OBJS)
	$(CC) -o $(NAME) $(OBJS) $(LFLAGS)

features.o : features.cpp
	$(CC) $(CFLAGS) -c features.cpp

clean:
	rm *.o 
	rm $(NAME)

