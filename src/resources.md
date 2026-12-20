---
title: Resources
layout: default
nav_order: 2
---

<link rel="stylesheet" href="/assets/css/main.css" type="text/css">

<h1>Resources</h1>

Here are some learning resources that I created. This includes teaching notes, motion planning
lecture slides (created jointly with <a href="https://imrclab.github.io/teaching/motion-planning" target="_blank" rel="noopener noreferrer">Wolfgang Hönig</a>), and code libraries that you might find helpful.

<!-- ------------------------------------------------------------------------------ -->

<h2>Teaching Notes</h2>

<ul>

{% assign pdfs = site.data.pdf-documents %}

{% for pdf in pdfs %}

<li class="link-item">
<a href="{{ pdf.html }}">{{ pdf.title }} ({{ pdf.date }})</a>
<a class="pdf-icon-link" href="{{ pdf.filename }}" target="_blank" rel="noopener noreferrer" title="PDF" aria-label="PDF"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 34 18" aria-hidden="true"><rect width="34" height="18" rx="2" fill="#c62828"/><text x="17" y="13" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" font-weight="700" fill="#ffffff">PDF</text></svg></a>
<span class="description">{{ pdf.description }}</span>
</li>

{% endfor %}

</ul>
 
<!-- ------------------------------------------------------------------------------ -->

<h2>Motion Planning Lecture Slides</h2>

The latest slides and videos are available on the <a href="https://imrclab.github.io/teaching/motion-planning" target="_blank" rel="noopener noreferrer">motion planning lecture page</a>.

<ul>
<li class="link-item"> 
<a href="/assets/lectures/motion-planning/01_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 1</a>
<span class="description">Organization, Introduction, Problem Formulation</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/02_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 2</a>
<span class="description">Transformations, Angular Representations, Metrics, Efficient Collision Checking</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/03_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 3</a>
<span class="description">Graph-based Planning: Representations, A*, Admissible Heuristics</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/04_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 4</a>
<span class="description">Advanced Search-Based Motion Planning</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/05_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 5</a>
<span class="description">Sampling-Based Geometric Motion Planning: PRMs</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/06_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 6</a>
<span class="description">Introduction to the Open Motion Planning Library
(OMPL)</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/07_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 7</a>
<span class="description">RRT, RRT*, Kinodynamic RRT</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/08_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 8</a>
<span class="description">Kinodynamic Planning: SST*, AO-x,
Geometric Planning: Informed RRT*, BIT*</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/09_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 9</a>
<span class="description">Sampling-Based Motion Planning: Theory and
Advanced Planners; Intro to Optimization</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/10_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 10</a>
<span class="description">Optimization-Based Motion Planning</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/11_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 11</a>
<span class="description">Optimization-Based Motion Planning: Differential Flatness and SCP</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/12_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 12</a>
<span class="description">Advanced Optimization, Comparison, and Hybrid
Approaches</span>
</li>

<li class="link-item"> 
<a href="/assets/lectures/motion-planning/13_lecture.pdf" target="_blank" rel="noopener noreferrer">Lecture 13</a>
<span class="description">Multi-robot Motion Planning</span>
</li>

</ul>

<!-- ------------------------------------------------------------------------------ -->

<h2>Code</h2>

<ul>

<li class="link-item"> 
<a href="https://github.com/aorthey/MotionExplorer" target="_blank" rel="noopener noreferrer">Motion Explorer</a>
<span class="description">
A framework to visualize the structure of planning problems using local-minima trees</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/ompl_benchmark_plotter" target="_blank" rel="noopener noreferrer">OMPL Benchmark Plotter</a>
<span class="description">Plot benchmarks from the Open Motion Planning Library (OMPL)</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/configuration-space-visualizer" target="_blank" rel="noopener noreferrer">Configuration Space Visualizer</a>
<span class="description">A tool for visualizing 2D configuration spaces for point robots.</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/cpp-util" target="_blank" rel="noopener noreferrer">CPP Util</a>
<span class="description">Several handy C/C++ utility functions</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/video_manipulation" target="_blank" rel="noopener noreferrer">FFmpeg Video Manipulation</a>
<span class="description">Interface to create and edit videos in Python using ffmpeg-python.</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/vim-snippets-additional" target="_blank" rel="noopener noreferrer">Vim Snippets Additional</a>
<span class="description">Vim snippets to optimize my workflow</span>
</li>

<li class="link-item"> 
<a href="https://github.com/aorthey/bpy-scripting" target="_blank" rel="noopener noreferrer">BPY Scripting</a>
<span class="description">Blender Python bpy scripts</span>
</li>

</ul>
