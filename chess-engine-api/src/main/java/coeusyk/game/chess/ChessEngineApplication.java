package coeusyk.game.chess;

import coeusyk.game.chess.core.search.SearchSwitches;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;


@SpringBootApplication
public class ChessEngineApplication {

	public static void main(String[] args) {
		// Fail closed: a bad vex.* search switch stops the server before anything starts.
		try {
			SearchSwitches.current();
		} catch (IllegalArgumentException e) {
			System.err.println("error: " + e.getMessage());
			System.exit(2);
		}
		SpringApplication.run(ChessEngineApplication.class, args);
	}

}
