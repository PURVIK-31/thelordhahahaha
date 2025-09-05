import json
import random
import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from .models import Category


def _resolve_slug_for_questions(category_slug: str) -> str:
    """Map certain category slugs to the closest available question bank.

    If a category does not have its own question files, alias it to an
    existing set so the quiz still works.
    """
    alias_map = {
        'it': 'computer-fundamentals',
    }
    return alias_map.get(category_slug, category_slug)

def landing_view(request):
    categories = Category.objects.all()
    return render(request, 'landing.html', {'categories': categories})

def load_questions(category):
    # Load questions from all difficulty levels
    difficulties = ['easy', 'medium', 'hard']
    questions_by_difficulty = {}

    resolved_slug = _resolve_slug_for_questions(category.slug)

    for difficulty in difficulties:
        try:
            file_path = f'core/questions/{resolved_slug}_{difficulty}.json'
            with open(file_path, 'r') as f:
                questions = json.load(f)
                questions_by_difficulty[difficulty] = questions
        except FileNotFoundError:
            questions_by_difficulty[difficulty] = []

    # Fallback: if still empty, try using computer-fundamentals as a last resort
    if not any(questions_by_difficulty.values()) and resolved_slug != 'computer-fundamentals':
        for difficulty in difficulties:
            try:
                file_path = f'core/questions/computer-fundamentals_{difficulty}.json'
                with open(file_path, 'r') as f:
                    questions = json.load(f)
                    questions_by_difficulty[difficulty] = questions
            except FileNotFoundError:
                questions_by_difficulty[difficulty] = []

    # Create a balanced mix: 7 easy, 7 medium, 6 hard (total 20)
    selected_questions = []
    
    # Take questions from each difficulty level
    easy_questions = random.sample(questions_by_difficulty.get('easy', []), 
                                 min(7, len(questions_by_difficulty.get('easy', []))))
    medium_questions = random.sample(questions_by_difficulty.get('medium', []), 
                                   min(7, len(questions_by_difficulty.get('medium', []))))
    hard_questions = random.sample(questions_by_difficulty.get('hard', []), 
                                 min(6, len(questions_by_difficulty.get('hard', []))))
    
    selected_questions.extend(easy_questions)
    selected_questions.extend(medium_questions)
    selected_questions.extend(hard_questions)
    
    # If we don't have enough questions, fill from available difficulties
    if len(selected_questions) < 20:
        all_remaining = []
        for difficulty in difficulties:
            remaining = [q for q in questions_by_difficulty.get(difficulty, []) 
                        if q not in selected_questions]
            all_remaining.extend(remaining)
        
        needed = 20 - len(selected_questions)
        additional = random.sample(all_remaining, min(needed, len(all_remaining)))
        selected_questions.extend(additional)
    
    return selected_questions

def quiz_view(request, slug):
    category = get_object_or_404(Category, slug=slug)

    if request.method == 'POST':
        attempt_id = request.POST.get('attempt_id')
        answers = {k[2:]: v for k, v in request.POST.items() 
                  if k.startswith('q_') and v}
        
        stored_questions = request.session.get(f'quiz_{attempt_id}', {})
        if not stored_questions:
            return redirect('landing')

        # Get total questions that were presented to the user
        total_questions = len(stored_questions)
        
        correct_count = 0
        topic_stats = {}
        wrong_answers_details = []

        # Debug: Print all stored questions
        print("=== STORED QUESTIONS ===")
        for q_id, q in stored_questions.items():
            print(f"ID: {q_id}, Answer: {q.get('answer')}, Question: {q.get('question', '')[:30]}...")
        
        print("=== USER ANSWERS ===")
        for q_id, answer in answers.items():
            print(f"Question {q_id}: User selected '{answer}'")
        
        # Process answered questions
        for q_id, answer in answers.items():
            question = stored_questions.get(q_id)
            if question:
                # Debug: Print comparison details
                print(f"\n=== PROCESSING QUESTION {q_id} ===")
                print(f"User selected: '{answer}' (type: {type(answer)})")
                print(f"Correct answer: '{question['answer']}' (type: {type(question['answer'])})")
                print(f"Are they equal? {answer == question['answer']}")
                print(f"Question: {question.get('question', '')[:50]}...")
                print(f"Options: {question.get('options', {})}")
                
                # Simple comparison: user's answer vs stored correct answer
                if answer == question['answer']:
                    correct_count += 1
                    topic = question['topic']
                    topic_stats[topic] = topic_stats.get(topic, {'correct': 0, 'incorrect': 0, 'total': 0})
                    topic_stats[topic]['correct'] += 1
                    topic_stats[topic]['total'] += 1
                    print(f"✓ CORRECT for topic: {topic}")
                else:
                    topic = question['topic']
                    topic_stats[topic] = topic_stats.get(topic, {'correct': 0, 'incorrect': 0, 'total': 0})
                    topic_stats[topic]['incorrect'] += 1
                    topic_stats[topic]['total'] += 1
                    print(f"✗ INCORRECT for topic: {topic}")
                    # Capture wrong answer details
                    wrong_answers_details.append({
                        'id': q_id,
                        'question': question.get('question'),
                        'topic': question.get('topic'),
                        'difficulty': question.get('difficulty'),
                        'selected_key': answer,
                        'selected_text': question.get('options', {}).get(answer, ''),
                        'correct_key': question['answer'],
                        'correct_text': question.get('options', {}).get(question['answer'], ''),
                    })

        # Process unanswered questions (count as incorrect)
        unanswered_count = 0
        for q_id, question in stored_questions.items():
            if q_id not in answers:
                unanswered_count += 1
                topic = question['topic']
                topic_stats[topic] = topic_stats.get(topic, {'correct': 0, 'incorrect': 0, 'total': 0})
                topic_stats[topic]['incorrect'] += 1
                topic_stats[topic]['total'] += 1

        # Enrich topic stats with percentage for convenience
        for t, stats in topic_stats.items():
            total = max(stats.get('total', 0), 1)
            stats['percentage'] = (stats.get('correct', 0) / total) * 100

        incorrect_count = len(answers) - correct_count + unanswered_count

        result = {
            'total': total_questions,
            'correct': correct_count,
            'incorrect': incorrect_count,
            'percentage': (correct_count / total_questions) * 100 if total_questions > 0 else 0,
            'topic_stats': topic_stats,
            'wrong_answers': wrong_answers_details,
        }

        request.session[f'result_{attempt_id}'] = result
        assessment_url = reverse('assessment', kwargs={'slug': slug}) + f'?attempt_id={attempt_id}'
        return redirect(assessment_url)

    questions = load_questions(category)
    attempt_id = str(uuid.uuid4())
    
    # Process questions: keep options in A,B,C,D order, just shuffle question order
    processed_questions = []
    question_store = {}
    
    for q in questions:
        # Create a copy for processing
        processed_q = q.copy()
        processed_q['original_id'] = q['id']
        
        # Keep options in original A,B,C,D order - don't randomize
        # Just remove the answer from display version
        processed_q.pop('answer', None)
        processed_questions.append(processed_q)
        
        # Store the COMPLETE original question data for evaluation
        question_store[str(q['id'])] = q.copy()  # Keep everything including answer
    
    # Store questions in session
    request.session[f'quiz_{attempt_id}'] = question_store
    
    # Debug: Print what we're storing
    print("=== STORING QUESTIONS IN SESSION ===")
    for q_id, q in question_store.items():
        print(f"Storing ID: {q_id}, Answer: {q.get('answer')}, Question: {q.get('question', '')[:30]}...")
    
    # Shuffle questions for display (but keep options in order)
    random.shuffle(processed_questions)
    
    return render(request, 'quiz.html', {
        'category': category,
        'questions': processed_questions,
        'attempt_id': attempt_id,
    })

def assessment_view(request, slug):
    category = get_object_or_404(Category, slug=slug)
    attempt_id = request.GET.get('attempt_id')
    
    if not attempt_id:
        return redirect('landing')
    
    result = request.session.get(f'result_{attempt_id}')
    if not result:
        return redirect('landing')

    topic_stats = result['topic_stats']
    strengths = []
    needs_improvement = []
    topic_breakdown = []

    for topic, stats in topic_stats.items():
        correct = stats.get('correct', 0)
        incorrect = stats.get('incorrect', 0)
        total = correct + incorrect
        
        if total > 0:  # Only process topics that have questions
            percentage = (correct / total) * 100
            topic_breakdown.append({
                'topic': topic,
                'correct': correct,
                'incorrect': incorrect,
                'total': total,
                'percentage': percentage,
            })
            
            if percentage >= 70:
                strengths.append(topic)
            else:
                needs_improvement.append(topic)

    # Sort topics by ascending performance to highlight areas of improvement
    topic_breakdown.sort(key=lambda x: x['percentage'])

    context = {
        'category': category,
        'result': result,
        'strengths': strengths,
        'needs_improvement': needs_improvement,
        'topic_breakdown': topic_breakdown,
    }
    
    return render(request, 'assessment.html', context)
