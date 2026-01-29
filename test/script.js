$(document).ready(function() {
    try {
        $('#ripple-background').ripples({
            resolution: 512, // The width and height of the WebGL texture. Higher is smoother but more demanding.
            dropRadius: 20,  // The size of the drop created by mouse interaction.
            perturbance: 0.04, // The amount of refraction/distortion.
            interactive: true, // Enable mouse movement and click interactions.
            // imageUrl: null, // Can be set here if not using CSS background-image.
            // crossOrigin: '' // If using an imageUrl from a different domain.
        });
    } catch (e) {
        $('.error').show().text(e);
        console.error("Error initializing ripples:", e);
        // Provide a fallback or notify the user if WebGL is not supported or an error occurs.
        $('#ripple-background').css('background-color', '#2E3C4F'); // Fallback background
    }

    // Optional: Programmatically add a drop
    // setInterval(function() {
    //     var $el = $('#ripple-background');
    //     var x = Math.random() * $el.outerWidth();
    //     var y = Math.random() * $el.outerHeight();
    //     var dropRadius = 20;
    //     var strength = 0.04 + Math.random() * 0.04;
    //     $el.ripples('drop', x, y, dropRadius, strength);
    // }, 4000); // Add a random drop every 4 seconds
});