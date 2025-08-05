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

_original_stdout = sys.__stdout__
_current_tee = None

def setup_logging(log_file='app.log', log_level=logging.INFO, force_reconfigure=False):
    """Set up logging and print capture"""
    global _current_tee
    
    # If reconfiguring, clear existing handlers
    if force_reconfigure:
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            handler.close()  # Important: close file handles
            root_logger.removeHandler(handler)
        
        # Reset logging configuration
        logging.shutdown()
        
        # Restore stdout temporarily to avoid multiple captures
        if _current_tee:
            sys.stdout = _original_stdout
    
    # Set up logging
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file)
        ],
        force=force_reconfigure  # This forces reconfiguration in Python 3.8+
    )
    
    logger = logging.getLogger(__name__)
    
    _current_tee = EDALogger(logger)
    sys.stdout = _current_tee
    
    return logger


def restore_stdout():
    """Restore original stdout"""
    sys.stdout = sys.__stdout__
