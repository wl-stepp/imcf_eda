import logging
import sys
import re

class EDALogger:
    """Captures print output and sends it to both console and logger"""
    def __init__(self, logger, level=logging.INFO):
        self.logger = logger
        self.level = level
        self.terminal = sys.stdout
        self.buffer = ""
        
    def write(self, message):
        # Write to console
        self.terminal.write(message)

        # Add to buffer for logging
        self.buffer += message
        
        # If we have complete lines, log them
        if '\n' in self.buffer:
            lines = self.buffer.split('\n')
            # Keep the last incomplete line in buffer
            self.buffer = lines[-1]
            
            # Log complete lines
            for line in lines[:-1]:
                clean_line = self._clean_ansi(line.strip())
                if clean_line:  # Only log non-empty lines
                    self.logger.log(self.level, f"PRINT: {clean_line}")

    def flush(self):
        self.terminal.flush()
        # Log any remaining buffer content
        if self.buffer.strip():
            clean_line = self._clean_ansi(self.buffer.strip())
            if clean_line:
                self.logger.log(self.level, f"PRINT: {clean_line}")
            self.buffer = ""
    
    def _clean_ansi(self, text):
        """Remove ANSI escape sequences from text"""
        # Remove ANSI color codes and formatting
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

def setup_logging(log_file='app.log', log_level=logging.INFO):
    """Set up log        # Add to buffer for logging
        self.buffer += message
        
        # If we have complete lines, log them
        if '\n' in self.buffer:
            lines = self.buffer.split('\n')
            # Keep the last incomplete line in buffer
            self.buffer = lines[-1]
            
            # Log complete lines
            for line in lines[:-1]:
                clean_line = self._clean_ansi(line.strip())
                if clean_line:  # Only log non-empty lines
                    self.logger.log(self.level, f"PRINT: {clean_line}")ging and print capture"""
    # Set up logging - only to file
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file)
        ]
    )
    
    logger = logging.getLogger(__name__)
    
    # Redirect stdout to capture print statements
    sys.stdout = EDALogger(logger)
    
    return logger

def restore_stdout():
    """Restore original stdout"""
    sys.stdout = sys.__stdout__
