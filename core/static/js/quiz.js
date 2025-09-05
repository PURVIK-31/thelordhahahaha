document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('quiz-form');
    const timerElement = document.getElementById('timer');
    const progressFill = document.getElementById('progress-fill');
    const questionCounter = document.getElementById('question-counter');
    
    // Set quiz duration (20 minutes)
    const quizDuration = 20 * 60; // in seconds
    let timeLeft = quizDuration;
    
    // Get total questions count
    const totalQuestions = document.querySelectorAll('.question').length;
    let answeredQuestions = 0;
    
    // Start the timer
    const timer = setInterval(function() {
        timeLeft--;
        
        // Update timer display
        const minutes = Math.floor(timeLeft / 60);
        const seconds = timeLeft % 60;
        timerElement.textContent = `Time remaining: ${minutes}:${seconds.toString().padStart(2, '0')}`;
        
        // Check if time is up
        if (timeLeft <= 0) {
            clearInterval(timer);
            form.submit();
        }
    }, 1000);
    
    // Function to update progress
    function updateProgress() {
        const radioInputs = form.querySelectorAll('input[type="radio"]:checked');
        answeredQuestions = radioInputs.length;
        
        // Update progress bar
        const progressPercent = (answeredQuestions / totalQuestions) * 100;
        progressFill.style.width = progressPercent + '%';
        
        // Update question counter
        questionCounter.textContent = `${answeredQuestions} of ${totalQuestions} answered`;
    }
    
    // Listen for radio button changes
    const radioInputs = form.querySelectorAll('input[type="radio"]');
    radioInputs.forEach(input => {
        input.addEventListener('change', updateProgress);
    });
    
    // Initial progress update
    updateProgress();
    
    // Add smooth scrolling to questions
    const questions = document.querySelectorAll('.question');
    questions.forEach((question, index) => {
        question.addEventListener('click', function() {
            question.scrollIntoView({ 
                behavior: 'smooth', 
                block: 'center' 
            });
        });
    });
    
    // Disable form submission while submitting to prevent double submissions
    form.addEventListener('submit', function() {
        const submitButton = form.querySelector('button[type="submit"]');
        submitButton.disabled = true;
        submitButton.textContent = 'Submitting...';
        
        // Stop the timer
        clearInterval(timer);
    });
});
