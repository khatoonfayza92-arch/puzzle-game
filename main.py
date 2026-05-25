import random
import math
import time
from js import document, window, setTimeout, setInterval, clearTimeout, clearInterval, alert
from pyodide.ffi import create_proxy

size = 0
tiles = []
emptyIndex = 0
moves = 0
startTime = 0
timerInterval = None
currentImage = None
tileElements = {}
tornadoTimer = None

PUZZLE_SIZE = 400
currentGap = 4
PADDING = 12

imageOptions = {
    "nature": {"label": "Nature", "url": f"https://picsum.photos/id/1025/{PUZZLE_SIZE}/{PUZZLE_SIZE}", "complexity": 1},
    "city": {"label": "City", "url": f"https://picsum.photos/id/1043/{PUZZLE_SIZE}/{PUZZLE_SIZE}", "complexity": 2},
    "abstract": {"label": "Abstract", "url": f"https://picsum.photos/id/1063/{PUZZLE_SIZE}/{PUZZLE_SIZE}", "complexity": 3}
}

MAX_LEVEL = 25
levelOrder = [i + 2 for i in range(MAX_LEVEL - 1)]

click_proxies = []

def getNextDifficulty(current, time_val, moves_val, complexity):
    expectedTime = current * current * 3 * complexity
    expectedMoves = current * current * 4 * complexity
    timeRatio = time_val / max(expectedTime, 1)
    moveRatio = moves_val / max(expectedMoves, 1)
    
    score = 100 - (timeRatio * 25 + moveRatio * 25) + (3 - complexity) * 10
    
    levelJump = 1
    if score >= 85: levelJump = 3
    elif score >= 70: levelJump = 2
    elif score >= 45: levelJump = 1
    elif score >= 25: levelJump = 0
    else: levelJump = -1
    
    try:
        currentIndex = levelOrder.index(current)
    except ValueError:
        currentIndex = 0
        
    nextIndex = currentIndex + levelJump
    if nextIndex < 0: nextIndex = 0
    if nextIndex >= len(levelOrder): nextIndex = len(levelOrder) - 1
    
    return levelOrder[nextIndex]

def difficultyLabel(size_val):
    if size_val == 2: return "Level 1: Easy (2x2)"
    if size_val == 3: return "Level 2: Medium (3x3)"
    if size_val == 4: return "Level 3: Hard (4x4)"
    return f"Level {size_val - 1}: Extreme ({size_val}x{size_val})"

def initializeLevels():
    difficultySelect = document.getElementById('difficulty')
    difficultySelect.innerHTML = ''
    for size_val in levelOrder:
        option = document.createElement('option')
        option.value = str(size_val)
        option.text = difficultyLabel(size_val)
        if size_val == 3:
            option.selected = True
        difficultySelect.appendChild(option)

def isSolvable(puzzleArray, size_val):
    inversions = 0
    arr = [n for n in puzzleArray if n != size_val * size_val - 1]
    for i in range(len(arr) - 1):
        for j in range(i + 1, len(arr)):
            if arr[i] > arr[j]:
                inversions += 1
                
    emptyRowFromBottom = size_val - (puzzleArray.index(size_val * size_val - 1) // size_val)
    if size_val % 2 != 0:
        return inversions % 2 == 0
    else:
        return (inversions % 2 == 0) == (emptyRowFromBottom % 2 != 0)

def startGame(event=None):
    global size, currentGap, tiles, emptyIndex, tileElements, tornadoTimer, moves, startTime, timerInterval, currentImage, click_proxies
    
    size = int(document.getElementById('difficulty').value)
    selectedImageKey = document.getElementById('imageSelect').value
    currentImage = imageOptions[selectedImageKey]
    
    puzzle = document.getElementById('puzzle')
    puzzle.innerHTML = ''
    
    currentGap = 1 if size > 15 else 2 if size > 8 else 4
    
    containerSize = PUZZLE_SIZE + (size - 1) * currentGap
    puzzle.style.width = f"{containerSize}px"
    puzzle.style.height = f"{containerSize}px"
    
    tiles = list(range(size * size))
    
    isSolvedState = True
    while True:
        random.shuffle(tiles)
        isSolvedState = all(tiles[i] == i for i in range(len(tiles)))
        if isSolvable(tiles, size) and not isSolvedState:
            break
            
    emptyIndex = tiles.index(size * size - 1)
    
    tileElements = {}
    tileSize = PUZZLE_SIZE / size
    
    if tornadoTimer:
        clearTimeout(tornadoTimer)
        
    centerX = PADDING + containerSize / 2 - tileSize / 2
    centerY = PADDING + containerSize / 2 - tileSize / 2
    
    click_proxies = []

    for i in range(size * size):
        num = i
        tile = document.createElement('div')
        
        if num == size * size - 1:
            tile.classList.add('tile', 'empty')
        else:
            tile.classList.add('tile')
            bgX = (num % size) * tileSize
            bgY = (num // size) * tileSize
            tile.style.backgroundImage = f"url('{currentImage['url']}')"
            tile.style.backgroundPosition = f"-{bgX}px -{bgY}px"
            
        tile.style.width = f"{tileSize}px"
        tile.style.height = f"{tileSize}px"
        tile.style.backgroundSize = f"{PUZZLE_SIZE}px {PUZZLE_SIZE}px"
        
        borderRadius = 2 if size > 15 else 4 if size > 8 else 8
        tile.style.borderRadius = f"{borderRadius}px"
        
        tile.classList.add('shuffling')
        
        rotX = random.randint(0, 1080) - 540
        rotY = random.randint(0, 1080) - 540
        rotZ = random.randint(0, 1080) - 540
        
        tile.style.transform = f"translate3d({centerX}px, {centerY}px, 800px) rotateX({rotX}deg) rotateY({rotY}deg) rotateZ({rotZ}deg) scale(0.2)"
        tile.style.opacity = '0'
        
        staggerDelay = i * min(2 / (size * size), 0.05)
        tile.style.transitionDelay = f"{staggerDelay}s"
        
        def create_handler(n):
            def handler(e):
                handleTileClick(n)
            return create_proxy(handler)
            
        proxy = create_handler(num)
        click_proxies.append(proxy)
        tile.addEventListener('click', proxy)
        
        puzzle.appendChild(tile)
        tileElements[num] = tile
        
    # Force a browser reflow
    _ = puzzle.offsetWidth
    
    for i in range(size * size):
        tile = tileElements[i]
        tile.style.opacity = '1'
        updateTileTransform(tile, tiles.index(i), tileSize)
        
    def cleanup_tornado():
        for i in range(size * size):
            tile = tileElements.get(i)
            if tile:
                tile.style.transitionDelay = '0s'
                tile.classList.remove('shuffling')
    
    tornadoTimer = setTimeout(create_proxy(cleanup_tornado), 2500)
    
    moves = 0
    document.getElementById('moves').innerText = str(moves)
    document.getElementById('speed').innerText = '0.00'
    document.getElementById('performance').innerText = 'Ready'
    comp = 'Easy' if currentImage['complexity'] == 1 else 'Medium' if currentImage['complexity'] == 2 else 'Hard'
    document.getElementById('pictureDifficulty').innerText = f"{currentImage['label']} ({comp})"
    document.getElementById('reference-img').src = currentImage['url']
    
    startTime = time.time()
    if timerInterval:
        clearInterval(timerInterval)
    timerInterval = setInterval(create_proxy(updateTime), 1000)

def updateTileTransform(element, posIndex, tileSize):
    x = PADDING + (posIndex % size) * (tileSize + currentGap)
    y = PADDING + (posIndex // size) * (tileSize + currentGap)
    element.style.transform = f"translate3d({x}px, {y}px, 0px) rotateX(0deg) rotateY(0deg) rotateZ(0deg) scale(1)"

def handleTileClick(id):
    global emptyIndex, moves
    currentIndex = tiles.index(id)
    
    validMoves = [
        emptyIndex - 1,
        emptyIndex + 1,
        emptyIndex - size,
        emptyIndex + size
    ]
    
    if currentIndex == emptyIndex - 1 and emptyIndex % size == 0:
        return
    if currentIndex == emptyIndex + 1 and currentIndex % size == 0:
        return
        
    if currentIndex in validMoves:
        tiles[currentIndex], tiles[emptyIndex] = tiles[emptyIndex], tiles[currentIndex]
        
        tileSize = PUZZLE_SIZE / size
        
        updateTileTransform(tileElements[id], emptyIndex, tileSize)
        updateTileTransform(tileElements[size * size - 1], currentIndex, tileSize)
        
        emptyIndex = currentIndex
        
        moves += 1
        document.getElementById('moves').innerText = str(moves)
        
        checkWin()

def checkWin():
    correct = list(range(size * size))
    if tiles == correct:
        clearInterval(timerInterval)
        time_elapsed = int(time.time() - startTime)
        speed = moves / max(time_elapsed, 1)
        document.getElementById('speed').innerText = f"{speed:.2f}"
        document.getElementById('performance').innerText = calculatePerformance(time_elapsed, moves, size, currentImage['complexity'])
        
        nextDifficulty = getNextDifficulty(size, time_elapsed, moves, currentImage['complexity'])
        nextLabel = difficultyLabel(nextDifficulty)
        
        def show_alert():
            alert(f"🎉 You solved the puzzle!\nTime: {time_elapsed}s\nSpeed: {speed:.2f} moves/sec\nRating: {document.getElementById('performance').innerText}\n\nBased on your speed, you are moving to: {nextLabel}")
            def restart():
                document.getElementById('difficulty').value = str(nextDifficulty)
                startGame()
            setTimeout(create_proxy(restart), 500)
            
        setTimeout(create_proxy(show_alert), 300)

def calculatePerformance(time_val, moves_val, size_val, complexity):
    expectedTime = size_val * size_val * 3 * complexity
    expectedMoves = size_val * size_val * 4 * complexity
    timeRatio = time_val / max(expectedTime, 1)
    moveRatio = moves_val / max(expectedMoves, 1)
    score = 100 - (timeRatio * 25 + moveRatio * 25) + (3 - complexity) * 10
    
    if score >= 70: return 'Expert'
    if score >= 50: return 'Advanced'
    if score >= 30: return 'Intermediate'
    return 'Beginner'

def updateTime():
    time_elapsed = int(time.time() - startTime)
    document.getElementById('time').innerText = str(time_elapsed)

# Initialize
initializeLevels()

document.getElementById('difficulty').addEventListener('change', create_proxy(startGame))
document.getElementById('imageSelect').addEventListener('change', create_proxy(startGame))
restart_btns = document.getElementsByClassName('restart-btn')
for i in range(restart_btns.length):
    restart_btns[i].addEventListener('click', create_proxy(startGame))

startGame()
