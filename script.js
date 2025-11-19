// Custom cursor functionality
document.addEventListener('DOMContentLoaded', function() {
    const cursorDot = document.getElementById('cursor-dot');
    
    // Move cursor dot with mouse
    document.addEventListener('mousemove', (e) => {
        cursorDot.style.left = e.pageX + 'px';
        cursorDot.style.top = e.pageY + 'px';
    });
    
    // Button click handlers to show different forms
    const btn1 = document.getElementById('btn1');
    const btn2 = document.getElementById('btn2');
    const form1 = document.getElementById('form1');
    const form2 = document.getElementById('form2');
    
    btn1.addEventListener('click', () => {
        form1.style.display = 'block';
        form2.style.display = 'none';
        btn1.classList.add('active');
        btn2.classList.remove('active');
    });
    
    btn2.addEventListener('click', () => {
        form1.style.display = 'none';
        form2.style.display = 'block';
        btn1.classList.remove('active');
        btn2.classList.add('active');
    });
    
    // Form submission handlers
    const consultationForm = document.getElementById('consultation-form');
    const serviceForm = document.getElementById('service-form');
    
    consultationForm.addEventListener('submit', function(e) {
        e.preventDefault();
        // Get form data
        const name = document.getElementById('name1').value;
        const phone = document.getElementById('phone1').value;
        const email = document.getElementById('email1').value;
        const question = document.getElementById('question').value;
        
        // In a real application, you would send this data to a server
        console.log('Consultation form submitted:', { name, phone, email, question });
        
        // Show success message
        alert('Спасибо! Ваша заявка на консультацию принята. Мы свяжемся с вами в ближайшее время.');
        
        // Reset form
        consultationForm.reset();
    });
    
    serviceForm.addEventListener('submit', function(e) {
        e.preventDefault();
        // Get form data
        const name = document.getElementById('name2').value;
        const phone = document.getElementById('phone2').value;
        const serviceType = document.getElementById('service-type').value;
        const message = document.getElementById('message').value;
        
        // In a real application, you would send this data to a server
        console.log('Service form submitted:', { name, phone, serviceType, message });
        
        // Show success message
        alert('Спасибо! Ваша заявка на услуги принята. Мы свяжемся с вами в ближайшее время.');
        
        // Reset form
        serviceForm.reset();
    });
    
    // Add hover effects for buttons
    const buttons = document.querySelectorAll('.btn');
    buttons.forEach(button => {
        button.addEventListener('mouseenter', () => {
            cursorDot.style.width = '20px';
            cursorDot.style.height = '20px';
        });
        
        button.addEventListener('mouseleave', () => {
            cursorDot.style.width = '12px';
            cursorDot.style.height = '12px';
        });
    });
    
    // Add hover effects for form inputs
    const inputs = document.querySelectorAll('input, select, textarea');
    inputs.forEach(input => {
        input.addEventListener('mouseenter', () => {
            cursorDot.style.width = '16px';
            cursorDot.style.height = '16px';
        });
        
        input.addEventListener('mouseleave', () => {
            cursorDot.style.width = '12px';
            cursorDot.style.height = '12px';
        });
    });
});